"""Verify offline AI predictions, persistence and retrieval using authored synthetic cases."""

import argparse
import json
from pathlib import Path
from statistics import mean
from uuid import uuid4

from livelens.ai.analytics import anomalies, discover, drift, fixture_series, forecast
from livelens.ai.config import settings
from livelens.ai.fixtures import QUERIES, TEXTS
from livelens.ai.inference import Intelligence
from livelens.ai.models import catalogue
from livelens.ai.store import Warehouse
from livelens.ai.training import log_result
from livelens.schema import normalize, utc_now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["lightweight", "advanced"], default="advanced")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = settings().model_copy(update={"profile": args.profile})
    root = config.root / "demo" / uuid4().hex[:12]
    store = Warehouse(root)
    store.migrate()
    runner = Intelligence(config)
    relevant = {}
    rows = []
    for domain, texts in TEXTS.items():
        candidates = []
        for index, text in enumerate(texts):
            record = normalize(
                "simulator",
                {
                    "source_record_id": f"ai-demo:{domain}:{index}",
                    "title": text,
                    "event_type": "synthetic",
                    "published_at": utc_now(),
                    "source_metadata": {"fixture_domain": domain},
                },
                {domain: [text]},
            )
            candidates.append(record.event_id)
            rows.extend(runner.infer(record))
        relevant[domain] = set(candidates)
    identifier = store.stage(rows)
    delivered = store.flush()
    store.stage(rows)
    assert store.flush() == 0 and delivered == len(rows)
    feedback = next(row for row in rows if row.task == "sentiment" and row.status == "review")
    review_id = store.feedback(feedback.prediction_id, "negative", "Controlled review example")
    evaluation = []
    revision = catalogue()["embedding"]["revision"]
    if any(row.task == "embedding" and row.output.get("vector") for row in rows):
        for domain, query in QUERIES.items():
            vector = runner.pretrained.embeddings([query])[0]
            matches = store.search(vector, revision, limit=4)
            hits = [row["event_id"] in relevant[domain] for row in matches]
            evaluation.append(
                {
                    "domain": domain,
                    "precision_at_4": sum(hits) / 4,
                    "recall_at_4": sum(hits) / len(relevant[domain]),
                    "reciprocal_rank": next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0),
                }
            )
    scores = (
        {
            name: mean(row[name] for row in evaluation)
            for name in ("precision_at_4", "recall_at_4", "reciprocal_rank")
        }
        if evaluation
        else {}
    )
    series = fixture_series()
    expected = {60, 74}
    alerts = anomalies(series)
    quality = {}
    for key in ("rolling_alert", "isolation_alert"):
        observed = {row["index"] for row in alerts if row[key]}
        quality[key] = {
            "precision": len(expected & observed) / max(len(observed), 1),
            "recall": len(expected & observed) / len(expected),
        }
    from collections import Counter

    result = {
        "dataset": "authored synthetic retrieval judgments and controlled time-series fixtures",
        "batch_id": identifier,
        "stored_predictions": delivered,
        "duplicate_retry_writes": 0,
        "task_statuses": {
            task: dict(Counter(row.status for row in rows if row.task == task))
            for task in sorted({r.task for r in rows})
        },
        "retrieval_details": evaluation,
        "retrieval_mean": scores,
        "topics": discover(store.list("embedding")) if evaluation else None,
        "alerts": alerts,
        "anomaly_quality": quality,
        "forecast": forecast(series),
        "drift": drift(
            [{"label": "neutral", "source": "simulator"}] * 30,
            [{"label": "negative", "source": "simulator"}] * 30,
        ),
        "feedback_id": review_id,
        "examples": [
            {"model": row.model, "task": row.task, "label": row.label, "output": row.output}
            for row in rows
            if row.task in {"aspects", "emotions", "entities"}
        ][:9],
    }
    if evaluation:
        result["embedding_run_id"] = log_result(
            config,
            "embedding-retrieval",
            {"backend": "exact-cosine", "judgments": len(evaluation), "revision": revision},
            scores,
        )
    output = args.output or root / "demo.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "stored": delivered, "retrieval": scores}))
    store.engine.dispose()


if __name__ == "__main__":
    main()
