"""Reproduce Spark processing and checkpoint retry with file input and SQLite."""

import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from livelens.connectors import simulate
from livelens.schema import normalize, utc_now
from livelens.streaming.kafka import envelope


def main():
    run = f"offline-{uuid4().hex[:12]}"
    root = Path("data/streaming") / run
    inbox = root / "inbox"
    inbox.mkdir(parents=True)
    os.environ.update(LIVELENS_STREAM_ROOT=str(root), LIVELENS_STREAM_PREFIX=run)
    now = utc_now()
    records = list(simulate(20, 7, "normal", ["Technology"]))
    values = [
        envelope(normalize("simulator", r, {"Technology": ["technology"]}), run) for r in records
    ]
    values.append(values[0])
    values.append({"event": None, "run_id": run, "upstream_rejection": {"error_category": "test"}})
    with (inbox / "batch.json").open("w", encoding="utf-8") as output:
        for index, value in enumerate(values):
            output.write(
                json.dumps(
                    {
                        "value": json.dumps(value),
                        "topic": f"{run}.raw",
                        "partition": 0,
                        "offset": index,
                        "timestamp": now.isoformat(),
                    }
                )
                + "\n"
            )
    for _ in range(2):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "livelens.cli",
                "stream",
                "start",
                "--once",
                "--offline",
                str(inbox),
            ],
            check=True,
        )
    subprocess.run(
        [sys.executable, "-m", "livelens.cli", "reconcile", run, "--offline", "--expected", "22"],
        check=True,
    )


if __name__ == "__main__":
    main()
