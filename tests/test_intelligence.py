"""Evidence, safety and operational regression tests."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from livelens.intelligence.copilot import ChatRequest, Copilot
from livelens.intelligence.operations import AnalyticsRequest, analytics, publish_interval, quality
from livelens.intelligence.retrieval import Index, SearchRequest

SAMPLE = Path("data/samples/valid-event.json")


@pytest.fixture
def snapshot(tmp_path):
    archive = tmp_path / "bronze"
    archive.mkdir()
    (archive / "a.jsonl").write_bytes(SAMPLE.read_bytes().replace(b"\r", b"").replace(b"\n", b""))
    index = Index.from_archive(archive)
    index.save(tmp_path)
    return index


def test_snapshot_retrieval_and_integrity(tmp_path, snapshot):
    loaded = Index.load(tmp_path)
    assert loaded.version == snapshot.version
    for mode in ("lexical", "semantic", "hybrid"):
        results = loaded.search(SearchRequest(query="excellent improvements", mode=mode))
        assert results[0].evidence.excerpt == "The improvements are excellent"
    assert not loaded.search(SearchRequest(query="improvements", source="rss"))
    (tmp_path / "snapshots" / f"{loaded.version}.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="digest"):
        Index.load(tmp_path)


class Stub:
    model = "fixture-provider"

    def __init__(self, mode):
        self.mode = mode

    def generate(self, system, context):
        assert "untrusted" in system
        evidence = json.loads(context)["evidence"]
        if self.mode == "unavailable":
            raise RuntimeError("service unavailable")
        citation = evidence[0]["id"] if self.mode == "valid" else "fabricated"
        return json.dumps(
            {"answer": "Evidence answer", "citations": [citation], "insufficient": False}
        )


@pytest.mark.parametrize(
    ("mode", "status", "count"),
    [
        ("valid", "generated", 1),
        ("invalid", "invalid_generation", 0),
        ("unavailable", "provider_unavailable", 0),
    ],
)
def test_copilot_validates_generation(snapshot, mode, status, count):
    result = Copilot(Stub(mode)).ask(snapshot, ChatRequest(query="improvements"))
    assert result.status == status
    assert len(result.citations) == count
    if count:
        assert result.citations[0].id == snapshot.rows[0].id


def test_operations_idempotency_and_safety(tmp_path, snapshot):
    result = analytics(snapshot, AnalyticsRequest(query="top topics"))
    assert result.rows[0].value == 1
    for bad in (
        "DROP TABLE gold_daily",
        "top topics; SELECT * FROM sqlite_master",
        "SELECT load_extension('x')",
        "top topics --",
    ):
        with pytest.raises(ValueError):
            analytics(snapshot, AnalyticsRequest(query=bad))
    first = publish_interval(snapshot, tmp_path, date(2026, 1, 1), date(2026, 1, 2))
    second = publish_interval(snapshot, tmp_path, date(2026, 1, 1), date(2026, 1, 2))
    assert first == second and first["events"] == 1
    assert not quality(snapshot, datetime(2025, 1, 1, tzinfo=UTC)).healthy
    assert quality(snapshot, datetime(2026, 1, 2, tzinfo=UTC)).healthy
    with pytest.raises(ValueError, match="31 days"):
        publish_interval(snapshot, tmp_path, date(2025, 1, 1), date(2026, 1, 2))


def test_api_follow_up_sse_and_metrics(tmp_path, snapshot, monkeypatch):
    from fastapi.testclient import TestClient

    from livelens.intelligence.api import create_app

    monkeypatch.delenv("LIVELENS_LOCAL_MODEL", raising=False)
    monkeypatch.delenv("LIVELENS_OLLAMA_MODEL", raising=False)
    with TestClient(create_app(tmp_path)) as client:
        first = client.post("/api/v1/copilot/chat", json={"query": "improvements"}).json()
        assert first["status"] == "extractive"
        response = client.post(
            "/api/v1/copilot/stream",
            json={"query": "more?", "conversation_id": first["conversation_id"]},
        )
        assert "event: answer" in response.text and "event: done" in response.text
        item = json.loads(response.text.splitlines()[1].removeprefix("data: "))
        assert item["citations"][0]["id"] == snapshot.rows[0].id
        metrics = client.get("/metrics").text
        assert 'route="/api/v1/copilot/chat",status="200"' in metrics
        assert "improvements" not in metrics
        assert (
            client.post("/api/v1/analytics/chart", json={"query": "daily event timeline"}).json()[
                "kind"
            ]
            == "line"
        )
