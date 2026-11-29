import json
from threading import Event, Lock

import pyarrow.parquet as pq
import pytest
import requests
from pydantic import ValidationError

from livelens.config import Settings, SourceSettings, load_config
from livelens.connectors import HTTP, RSS, HackerNews, Reddit, Unavailable, simulate
from livelens.engine import Engine
from livelens.schema import Event as LensEvent
from livelens.schema import match_topics, normalize
from livelens.storage import LocalSink, ObjectSink


def fixture_record():
    return next(simulate(1, 42, "normal", ["Artificial Intelligence"]))


def test_topics_and_stable_identity():
    topics = {"Artificial Intelligence": ["ai", "artificial intelligence"]}
    assert match_topics("chair", topics) == []
    a = normalize("simulator", fixture_record(), topics)
    b = normalize("simulator", fixture_record(), topics)
    assert a.event_id == b.event_id
    assert a.matched_topics == ["Artificial Intelligence"]
    assert a.ingested_at.utcoffset().total_seconds() == 0


@pytest.mark.parametrize(
    "change",
    [
        {"title": None},
        {"title": "  "},
        {"published_at": "yesterday"},
        {"published_at": "2026-01-01T00:00:00"},
        {"schema_version": "2.0"},
        {"source_record_id": 44},
        {"source_record_id": ""},
        {"content": ["wrong type"]},
    ],
)
def test_invalid_normalized_record(change):
    with pytest.raises(ValidationError):
        normalize("simulator", {**fixture_record(), **change}, {})


@pytest.mark.parametrize(
    "change",
    [
        {"event_id": "a" * 64},
        {"source": "unknown"},
        {"is_synthetic": False},
    ],
)
def test_invalid_event(change):
    valid = normalize("simulator", fixture_record(), {}).model_dump()
    with pytest.raises(ValidationError):
        LensEvent.model_validate({**valid, **change})


def test_config(monkeypatch):
    monkeypatch.setenv("LIVELENS_WORKERS", "2")
    settings, sources, topics = load_config()
    assert settings.workers == 2
    assert sources["rss"].feeds and topics["Finance"]
    monkeypatch.setenv("LIVELENS_WORKERS", "0")
    with pytest.raises(ValidationError):
        load_config()


def test_simulation():
    topics = ["ai", "cloud"]
    assert list(simulate(32, 32, "recovery", topics)) == list(simulate(32, 32, "recovery", topics))
    assert list(simulate(32, 32, "recovery", topics)) != list(simulate(32, 33, "recovery", topics))
    rows = list(simulate(30, 1, "burst", topics))
    assert all(row["source_metadata"]["fixture_sentiment"] == "negative" for row in rows[15:])
    assert "simulated_outage" in list(simulate(8, 2, "recovery", topics))[3]


def test_retry_after(monkeypatch):
    class Stop(Event):
        def __init__(self):
            super().__init__()
            self.delays = []

        def wait(self, delay):
            self.delays.append(delay)
            return False

    responses = iter([429, 503, 200])

    def get(*args, **kwargs):
        response = requests.Response()
        response.status_code = next(responses)
        response.headers["Retry-After"] = "2"
        assert kwargs["timeout"] == 5
        return response

    monkeypatch.setattr(requests, "get", get)
    stop = Stop()
    retries = []
    assert HTTP(5, 3, stop, retries.append).get("https://example.org").ok
    assert retries == [429, 503]
    assert stop.delays == [2, 2]


def test_long_retry_is_deferred(monkeypatch):
    response = requests.Response()
    response.status_code = 429
    response.headers["Retry-After"] = "120"
    monkeypatch.setattr(requests, "get", lambda *a, **k: response)
    with pytest.raises(Unavailable):
        HTTP(5, 3, Event(), lambda _: None).get("https://example.org")


def test_hackernews_incremental(monkeypatch):
    visited = []
    items = {
        "newstories": [1, 2, 3],
        "1": {"type": "story", "title": "AI", "time": 1730000000, "by": "redacted"},
        "2": {"type": "story", "deleted": True},
        "3": None,
    }

    def get(url, **kwargs):
        key = url.split("/")[-1].split(".")[0]
        visited.append(key)
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(items[key]).encode()
        return response

    monkeypatch.setattr(requests, "get", get)
    adapter = HackerNews(HTTP(5, 1, Event(), lambda _: None), SourceSettings(limit=9, interval=1))
    records, checkpoint = adapter.poll(None)
    assert len(records) == 1 and checkpoint == "1,2"
    assert "by" not in records[0]["public_snapshot"]
    visited.clear()
    assert adapter.poll(checkpoint) == ([], "1,2")
    assert visited == ["newstories", "3"]


def test_rss_partial_failure(monkeypatch):
    def get(url, **kwargs):
        response = requests.Response()
        response.status_code = 200
        response._content = (
            b"<rss version='2.0'><channel><title>Feed</title><item>"
            b"<title>Open source software</title><guid>x</guid>"
            b"</item></channel></rss>"
            if "good" in url
            else b"not XML"
        )
        return response

    monkeypatch.setattr(requests, "get", get)
    cfg = SourceSettings(
        limit=9,
        interval=1,
        feeds={"Broken": "https://bad.example.org", "Good": "https://good.example.org"},
    )
    rows, _ = RSS(HTTP(5, 1, Event(), lambda _: None), cfg).poll(None)
    assert len(rows) == 1 and rows[0]["published_at"] is None


def test_reddit_approved_listing(monkeypatch):
    from types import SimpleNamespace

    import praw

    for name in ("CLIENT_ID", "CLIENT_SECRET", "USER_AGENT"):
        monkeypatch.setenv(f"REDDIT_{name}", "fixture")
    post = SimpleNamespace(
        id="abc",
        title="Software release",
        selftext="Example",
        permalink="/r/technology/comments/abc/post/",
        created_utc=1730000000,
        subreddit=SimpleNamespace(display_name="technology"),
        score=10,
        num_comments=3,
        author="not collected",
    )

    def client(**options):
        assert options["requestor_kwargs"]["timeout"] == 5
        return SimpleNamespace(subreddit=lambda name: SimpleNamespace(new=lambda limit: [post]))

    monkeypatch.setattr(praw, "Reddit", client)
    config = SourceSettings(limit=5, interval=1, subreddits=["technology"])
    rows, _ = Reddit(HTTP(5, 1, Event(), lambda _: None), config).poll(None)
    assert rows[0]["source_record_id"] == "abc"
    assert "author" not in rows[0]["public_snapshot"]


def test_continuous_shutdown(tmp_path, monkeypatch):
    config = SourceSettings(interval=300, limit=5)
    engine = Engine(Settings(data_dir=tmp_path), {"hackernews": config}, {})

    def stop_after_one_poll(*args):
        engine.stop.set()
        return [], "41"

    monkeypatch.setattr(HackerNews, "poll", stop_after_one_poll)
    assert engine.poll(["hackernews"], True) == 0
    assert engine.state.checkpoint("hackernews") == "41"


def test_reddit_missing_credentials(monkeypatch):
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    with pytest.raises(Unavailable, match="missing"):
        Reddit(None, None).poll(None)


def test_restart_duplicate_and_quarantine(tmp_path):
    settings = Settings(data_dir=tmp_path, batch_size=3)
    first = Engine(settings, {}, {})
    first.process("simulator", simulate(10, 42, "malformed", ["Technology"]))
    assert first.metrics["accepted"] == 7
    assert first.metrics["rejected"] == 3
    assert first.metrics["duplicates"] == 1
    bronze = list(tmp_path.glob("bronze/**/*.jsonl"))
    ids = {
        json.loads(line)["event_id"] for path in bronze for line in path.read_text().splitlines()
    }
    parquet_ids = {
        row["event_id"]
        for path in tmp_path.glob("bronze/**/*.parquet")
        for row in pq.ParquetFile(path).read().to_pylist()
    }
    assert ids == parquet_ids and len(ids) == 7
    assert list(tmp_path.glob("quarantine/**/*.jsonl"))
    second = Engine(settings, {}, {})
    second.process("simulator", simulate(10, 42, "malformed", ["Technology"]))
    assert second.metrics["duplicates"] == 8
    assert len(bronze) == len(list(tmp_path.glob("bronze/**/*.jsonl")))


def test_write_failure_recovery(tmp_path):
    settings = Settings(data_dir=tmp_path)
    first = Engine(settings, {}, {})

    class InterruptedSink(LocalSink):
        def write(self, key, data):
            if key.endswith(".parquet"):
                raise OSError("Interrupted after JSONL was published")
            super().write(key, data)

    first.sink = InterruptedSink(tmp_path)
    with pytest.raises(OSError):
        first.process("simulator", [fixture_record()])
    assert first.state.summary()["pending_batches"] == 1
    second = Engine(settings, {}, {})
    second.process("simulator", [fixture_record()])
    assert second.state.summary()["pending_batches"] == 0
    assert second.metrics["duplicates"] == 1
    assert len(list(tmp_path.glob("bronze/**/*.jsonl"))) == 1
    assert len(list(tmp_path.glob("bronze/**/*.parquet"))) == 1


def test_source_failure_isolation(tmp_path, monkeypatch):
    from livelens.engine import Reddit as RedditAdapter

    def fail(*args):
        raise Unavailable("Unavailable")

    monkeypatch.setattr(RedditAdapter, "poll", fail)
    monkeypatch.setattr(
        HackerNews,
        "poll",
        lambda *args: (
            [
                {
                    "source_record_id": "42",
                    "event_type": "story",
                    "title": "AI release",
                    "source_metadata": {},
                }
            ],
            "42",
        ),
    )
    cfg = SourceSettings(interval=1, limit=5)
    engine = Engine(Settings(data_dir=tmp_path), {"reddit": cfg, "hackernews": cfg}, {"AI": ["ai"]})
    assert engine.poll(["reddit", "hackernews"], False) == 1
    assert engine.metrics["accepted"] == 1
    assert engine.state.checkpoint("hackernews") == "42"


def test_concurrent_publish(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    settings = Settings(data_dir=tmp_path)
    first = Engine(settings, {}, {})
    second = Engine(settings, {}, {})
    lock = Lock()
    results = []

    def run(engine):
        engine.process("simulator", [fixture_record()])
        with lock:
            results.append(engine.metrics["duplicates"])

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(run, [first, second]))
    assert sorted(results) == [0, 1]
    assert len(list(tmp_path.glob("bronze/**/*.jsonl"))) == 1


@pytest.mark.minio
def test_minio():
    import os
    import uuid

    if os.getenv("LIVELENS_TEST_MINIO") != "1":
        pytest.skip("Set LIVELENS_TEST_MINIO=1 to exercise a running MinIO")
    from dotenv import load_dotenv

    load_dotenv()
    sink = ObjectSink(5)
    sink.health()
    key = f"tests/{uuid.uuid4().hex}.jsonl"
    try:
        sink.write(key, b'{"sample":true}\n')
        assert sink.client.get_object(Bucket=sink.bucket, Key=key)["Body"].read() == (
            b'{"sample":true}\n'
        )
    finally:
        sink.client.delete_object(Bucket=sink.bucket, Key=key)
