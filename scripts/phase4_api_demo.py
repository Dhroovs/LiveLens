"""Capture reproducible example requests and responses over the synthetic snapshot."""

import argparse
import json
from pathlib import Path

from fastapi.testclient import TestClient

from livelens.intelligence.api import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/phase4-runtime/evidence"))
    parser.add_argument("--output", type=Path, default=Path("reports/phase4/api-example.json"))
    args = parser.parse_args()
    request = {"query": "How many megawatts did solar panels supply?", "limit": 3}
    with TestClient(create_app(args.root)) as client:
        result = client.post("/api/v1/copilot/chat", json=request)
        result.raise_for_status()
        answer = result.json()
        assert answer["citations"], answer["status"]
        chart = client.post(
            "/api/v1/analytics/chart",
            json={"query": "top topics", "limit": 5},
        )
        chart.raise_for_status()
    data = {"chat_request": request, "chat_response": answer, "chart_response": chart.json()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
