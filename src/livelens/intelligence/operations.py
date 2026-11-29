"""Bounded analytical queries and reproducible operational artifacts."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date, datetime
from os import getenv
from pathlib import Path
from time import monotonic
from typing import Literal

from pydantic import BaseModel, Field

from livelens.intelligence.retrieval import Index
from livelens.schema import digest
from livelens.storage import LocalSink

QUERIES = {
    "topics": "SELECT topic AS label, SUM(events) AS value FROM gold_daily GROUP BY topic ORDER BY value DESC, label LIMIT ?",
    "sources": "SELECT source AS label, SUM(events) AS value FROM gold_daily GROUP BY source ORDER BY value DESC, label LIMIT ?",
    "timeline": "SELECT day AS label, SUM(events) AS value FROM gold_daily GROUP BY day ORDER BY day DESC LIMIT ?",
}


POSTGRES_QUERIES = {
    "topics": "SELECT topic, SUM(event_count) FROM gold.gold_daily_topics GROUP BY topic ORDER BY 2 DESC, 1 LIMIT %s",
    "sources": "SELECT source, SUM(event_count) FROM gold.gold_daily_sources GROUP BY source ORDER BY 2 DESC, 1 LIMIT %s",
    "timeline": "SELECT day::text, SUM(event_count) FROM gold.gold_daily_sources GROUP BY day ORDER BY day DESC LIMIT %s",
}


class AnalyticsRequest(BaseModel):
    backend: Literal["snapshot", "warehouse"] = "snapshot"
    query: str = Field(min_length=1, max_length=300)
    limit: int = Field(10, ge=1, le=50)


class Datum(BaseModel):
    label: str
    value: int


class QueryResult(BaseModel):
    intent: str
    sql: str
    rows: list[Datum]
    snapshot: str | None
    backend: Literal["snapshot", "warehouse"] = "snapshot"


class Chart(BaseModel):
    kind: Literal["bar", "line"]
    x: Literal["label"] = "label"
    y: Literal["value"] = "value"
    values: list[Datum]


def observations(index: Index) -> dict:
    return {row.event_id: row for row in index.rows}


def daily_counts(index: Index, start: date | None = None, end: date | None = None) -> Counter:
    return Counter(
        (row.observed_at.date().isoformat(), row.source, row.topic)
        for row in observations(index).values()
        if (start is None or start <= row.observed_at.date())
        and (end is None or row.observed_at.date() < end)
    )


def analytics(index: Index, request: AnalyticsRequest) -> QueryResult:
    question = " ".join(request.query.casefold().split()).rstrip("?")
    allowed = {
        "top topics": "topics",
        "what topics are trending": "topics",
        "events by source": "sources",
        "which sources generated the most events": "sources",
        "daily event timeline": "timeline",
        "daily event volume": "timeline",
    }
    if question not in allowed:
        raise ValueError(
            "Supported questions are top topics, events by source and daily event timeline"
        )
    intent = allowed[question]
    if request.backend == "warehouse":
        from psycopg import Error, connect

        # A separate read-only account is provisioned by the warehouse owner.
        uri = getenv("LIVELENS_GOLD_READ_DSN")
        if not uri:
            raise RuntimeError("Warehouse reader is unavailable")
        sql = POSTGRES_QUERIES[intent]
        try:
            with connect(uri, connect_timeout=3) as conn:
                conn.read_only = True
                conn.execute("SET LOCAL search_path = pg_catalog")
                conn.execute("SET LOCAL statement_timeout = '3s'")
                rows = [
                    Datum(label=label, value=int(value))
                    for label, value in conn.execute(sql, (request.limit,))
                ]
        except Error as exc:
            raise RuntimeError("Warehouse reader is unavailable") from exc
        return QueryResult(intent=intent, sql=sql, rows=rows, snapshot=None, backend="warehouse")
    sql = QUERIES[intent]
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE gold_daily(day TEXT, source TEXT, topic TEXT, events INTEGER)")
        conn.executemany(
            "INSERT INTO gold_daily VALUES (?, ?, ?, ?)",
            ((*key, value) for key, value in daily_counts(index).items()),
        )
        conn.execute("PRAGMA query_only = ON")

        def authorize(action: int, first: str, second: str, *_: object) -> int:
            permitted = (
                action == sqlite3.SQLITE_SELECT
                or (action == sqlite3.SQLITE_READ and first == "gold_daily")
                or (action == sqlite3.SQLITE_FUNCTION and second == "sum")
            )
            return sqlite3.SQLITE_OK if permitted else sqlite3.SQLITE_DENY

        conn.set_authorizer(authorize)
        deadline = monotonic() + 1
        conn.set_progress_handler(lambda: int(monotonic() > deadline), 1000)
        rows = [
            Datum(label=label, value=value) for label, value in conn.execute(sql, (request.limit,))
        ]
    return QueryResult(intent=intent, sql=sql, rows=rows, snapshot=index.version)


class Quality(BaseModel):
    snapshot: str
    events: int
    chunks: int
    future_events: int
    unclassified_events: int
    pass_rate: float
    healthy: bool


def quality(index: Index, as_of: datetime) -> Quality:
    events = observations(index)
    future = sum(row.observed_at > as_of for row in events.values())
    missing = sum(row.topic == "unclassified" for row in events.values())
    rate = (len(events) - future) / len(events) if events else 0.0
    return Quality(
        snapshot=index.version,
        events=len(events),
        chunks=len(index.rows),
        future_events=future,
        unclassified_events=missing,
        pass_rate=rate,
        healthy=bool(events) and future == 0,
    )


def graph(index: Index, limit: int = 100) -> list[dict]:
    edges = Counter((row.topic, row.source) for row in observations(index).values())
    return [
        {"topic": topic, "source": source, "events": count}
        for (topic, source), count in sorted(edges.items(), key=lambda item: (-item[1], item[0]))[
            :limit
        ]
    ]


def publish_interval(index: Index, root: Path, start: date, end: date) -> dict:
    if not 1 <= (end - start).days <= 31:
        raise ValueError("Select an interval of 1 to 31 days")
    rows = [
        {"day": day, "source": source, "topic": topic, "events": count}
        for (day, source, topic), count in sorted(daily_counts(index, start, end).items())
    ]
    report = {
        "schema": 1,
        "snapshot": index.version,
        "start": start.isoformat(),
        "end_exclusive": end.isoformat(),
        "events": sum(row["events"] for row in rows),
        "series": rows,
    }
    key = digest(report)
    sink = LocalSink(root)
    sink.write(f"reports/{key}.json", json.dumps(report, indent=2).encode())
    return {"id": key, **report}
