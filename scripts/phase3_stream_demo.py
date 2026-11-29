"""Exercise Phase 3 against a running Kafka, PostgreSQL and local Spark runtime."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa

from livelens.ai.config import settings as ai_settings
from livelens.ai.fixtures import QUERIES, TEXTS
from livelens.ai.models import Pretrained, catalogue
from livelens.ai.store import Warehouse, predictions
from livelens.schema import normalize, utc_now
from livelens.streaming.config import database_url
from livelens.streaming.config import settings as kafka_settings
from livelens.streaming.kafka import Publisher, diagnostic, encode, envelope, messages


def command(*args):
    subprocess.run([sys.executable, "-m", "livelens.cli", *args], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("reports/phase3/stream-demo.json"))
    arguments = parser.parse_args()
    namespace = f"phase3-{uuid4().hex[:12]}"
    os.environ.update(
        LIVELENS_STREAM_PREFIX=namespace,
        LIVELENS_STREAM_ROOT=f"data/streaming/{namespace}",
        LIVELENS_AI_PROFILE="advanced",
    )
    config = kafka_settings()
    ai = ai_settings()
    command("database", "migrate")
    command("kafka", "init")
    command("ai", "migrate", "--vector")
    command("ai", "stream", "init")
    records = []
    for domain, texts in TEXTS.items():
        topic = f"{namespace}-{domain}"
        for index, text in enumerate(texts):
            event = normalize(
                "simulator",
                {
                    "source_record_id": f"{namespace}:{domain}:{index}",
                    "title": text,
                    "event_type": "synthetic",
                    "published_at": utc_now(),
                    "source_metadata": {"fixture_domain": domain},
                },
                {topic: [text]},
            )
            records.append((event.event_id, encode(envelope(event, namespace))))
    Publisher(config).send("raw", records)
    command("stream", "start", "--once", "--no-windows")
    command("ai", "stream", "start", "--limit", str(len(records)), "--seconds", "150")
    command(
        "ai",
        "stream",
        "start",
        "--limit",
        str(len(records)),
        "--seconds",
        "150",
        "--group",
        namespace + "-second-pass",
    )
    status = json.loads((ai.root / "stream" / f"{namespace}.json").read_text(encoding="utf-8"))
    assert status["processed"] == len(records) and status["published_predictions"] == 0
    ids = {item[0] for item in records}
    store = Warehouse(ai.root, database_url())
    try:
        with store.engine.connect() as conn:
            result = conn.execute(
                sa.select(predictions.c.task, predictions.c.status, sa.func.count())
                .where(predictions.c.event_id.in_(ids))
                .group_by(predictions.c.task, predictions.c.status)
                .order_by(predictions.c.task, predictions.c.status)
            ).all()
            extension = conn.execute(
                sa.text("SELECT extversion FROM pg_extension WHERE extname='vector'")
            ).scalar_one()
        revision = catalogue()["embedding"]["revision"]
        model = Pretrained(ai)
        found = {
            domain: store.search(
                model.embeddings([text])[0], revision, limit=4, topic=f"{namespace}-{domain}"
            )
            for domain, text in QUERIES.items()
        }
    finally:
        store.engine.dispose()
    count = sum(row[2] for row in result)
    consumer = diagnostic(config, namespace + "-inspect")
    try:
        seen = {
            json.loads(m.value())["prediction_id"]
            for m in messages(consumer, config.topic("ai.enriched"), count, 20)
        }
    finally:
        consumer.close()
    assert len(seen) == count and all(len(rows) == 4 for rows in found.values())
    observed = {
        "namespace": namespace,
        "events": len(ids),
        "predictions": count,
        "status_counts": [list(row) for row in result],
        "enriched_records": len(seen),
        "second_pass_writes": status["published_predictions"],
        "pgvector": extension,
        "filtered_search": {key: len(rows) for key, rows in found.items()},
    }
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(observed, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(observed, indent=2))


if __name__ == "__main__":
    main()
