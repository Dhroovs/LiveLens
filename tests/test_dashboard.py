"""Snapshot aggregation and dashboard route contract."""

from pathlib import Path

from fastapi.testclient import TestClient

from livelens.intelligence.api import create_app
from livelens.intelligence.dashboard import summarize
from livelens.intelligence.retrieval import Index, event_evidence
from livelens.schema import Event


def test_dashboard_counts_and_topic_filter(tmp_path: Path) -> None:
    event = Event.model_validate_json(Path("data/samples/valid-event.json").read_bytes())
    rows = event_evidence(event)
    index = Index(rows + [rows[0].model_copy(update={"chunk": 1})])
    index.save(tmp_path)
    assert summarize(index).total == 1
    with TestClient(create_app(tmp_path)) as client:
        response = client.get("/api/v1/dashboard")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == sum(data["sentiment"].values()) == 1
        assert data["events"][0]["id"] == event.event_id
        assert client.get("/api/v1/dashboard?topic=other").json()["events"] == []
        assert client.get("/api/v1/dashboard?limit=101").status_code == 422
