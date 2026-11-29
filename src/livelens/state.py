"""SQLite ledger and durable batch outbox."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from livelens.schema import utc_now


class State:
    def __init__(self, root: Path):
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "state.sqlite3"
        with self.transaction() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS pending (
                    id TEXT PRIMARY KEY, target TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sources (
                    source TEXT PRIMARY KEY, checkpoint TEXT, status TEXT, last_success TEXT
                );
            """)

    @contextmanager
    def transaction(self):
        conn = sqlite3.connect(self.path, timeout=30)
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                yield conn
        finally:
            conn.close()

    def stage(self, target, payload):
        with self.transaction() as conn:
            events = payload["events"]
            unique = []
            for event in events:
                inserted = conn.execute(
                    "INSERT OR IGNORE INTO events VALUES (?)", (event["event_id"],)
                )
                if inserted.rowcount:
                    unique.append(event)
            duplicate_count = len(events) - len(unique)
            payload["events"] = unique
            if any(payload[key] for key in ("events", "raw", "quarantine")):
                conn.execute(
                    "INSERT INTO pending VALUES (?, ?, ?)",
                    (uuid.uuid4().hex, target, json.dumps(payload, default=str)),
                )
        return duplicate_count

    def flush(self, target, publish):
        totals = [0, 0, 0]
        while True:
            with self.transaction() as conn:
                row = conn.execute(
                    "SELECT id, payload FROM pending WHERE target = ? ORDER BY rowid LIMIT 1",
                    (target,),
                ).fetchone()
                if row is None:
                    return totals
                batch, data = row
                payload = json.loads(data)
                size, files = publish(batch, payload)
                conn.execute("DELETE FROM pending WHERE id = ?", (batch,))
                totals[0] += size
                totals[1] += files
                totals[2] += len(payload["events"])

    def checkpoint(self, source):
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT checkpoint FROM sources WHERE source = ?", (source,)
            ).fetchone()
        return row[0] if row else None

    def status(self, source, success, checkpoint=None):
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO sources VALUES (?, ?, ?, ?)
                ON CONFLICT(source) DO UPDATE SET
                    checkpoint = CASE WHEN excluded.status = 'ok'
                        THEN excluded.checkpoint ELSE sources.checkpoint END,
                    status = excluded.status,
                    last_success = COALESCE(excluded.last_success, sources.last_success)
            """,
                (
                    source,
                    checkpoint,
                    "ok" if success else "unavailable",
                    utc_now().isoformat() if success else None,
                ),
            )

    def summary(self):
        with self.transaction() as conn:
            return {
                "recorded_ids": conn.execute("SELECT count(*) FROM events").fetchone()[0],
                "pending_batches": conn.execute("SELECT count(*) FROM pending").fetchone()[0],
                "sources": [
                    dict(zip(("source", "status", "last_success"), row, strict=True))
                    for row in conn.execute("SELECT source, status, last_success FROM sources")
                ],
            }
