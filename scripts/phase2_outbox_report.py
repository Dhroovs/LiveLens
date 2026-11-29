"""Validate and summarize the isolated Kafka-unavailable recovery probe."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("elapsed_seconds", type=int)
    parser.add_argument("--output", type=Path, default=Path("reports/phase2/outbox-recovery.json"))
    args = parser.parse_args()

    def read(name):
        return json.loads((args.state / f"{name}.json").read_text(encoding="utf-8"))

    pending, after, retry = read("pending"), read("after"), read("retry")
    assert pending["pending_batches"] == 1 and pending["recorded_ids"] == 25
    assert after["pending_batches"] == 0 and after["recorded_ids"] == 25
    assert retry["kafka_delivered"] == 25 and retry["duplicates"] == 25
    result = {
        "scenario": "producer started while its dedicated broker was unavailable",
        "pending_before_broker_start": pending["pending_batches"],
        "pending_after_retry": after["pending_batches"],
        "acknowledged_on_retry": retry["kafka_delivered"],
        "duplicate_retry_inputs": retry["duplicates"],
        "elapsed_seconds_including_broker_start": args.elapsed_seconds,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
