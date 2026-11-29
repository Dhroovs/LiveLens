"""Offline contract, model and delivery tests with opt-in pretrained checks."""

import json
import os
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("vaderSentiment")
pytest.importorskip("langdetect")

from livelens.ai import analytics, training
from livelens.ai.api import create_app, preview
from livelens.ai.config import AISettings
from livelens.ai.inference import Intelligence
from livelens.ai.models import Pretrained, classical
from livelens.ai.store import Warehouse
from livelens.ai.text import clean, language


def test_clean_negation_and_punctuation():
    text = "I can’t say this is good! &amp; 😢 https://example.org @account"
    result = clean(text, "twitter")
    assert "can’t" in result and "good!" in result and "😢" in result
    assert "http @user" in result
    assert language("ok") == ("und", None)


def test_dataset_splits_disjoint(tmp_path):
    folder = tmp_path / "datasets/test"
    folder.mkdir(parents=True)
    inputs = {"test": "duplicate post", "val": "a validation sample", "train": "Duplicate post"}
    for split, text in inputs.items():
        (folder / f"{split}_text.txt").write_text(text + "\n", encoding="utf-8")
        (folder / f"{split}_labels.txt").write_text("0\n", encoding="utf-8")
    rows, manifest = training.dataset(tmp_path, "test", False)
    assert rows["train"] == [] and rows["test"] == [("duplicate post", 0)]
    assert manifest["removed"]["train"] == 1


def test_fixture_training_and_safe_loading(tmp_path, monkeypatch):
    monkeypatch.setattr(training, "log_result", lambda *a, **k: "test-run")
    records = [
        [
            (f"{word} {kind} sample {i}", label)
            for label, word in enumerate(("awful hate", "previous announcement", "excellent love"))
            for i in range(12)
        ]
        for kind in ("train", "validation", "heldout")
    ]
    splits = dict(zip(("train", "val", "test"), records, strict=True))
    config = AISettings(root=tmp_path)
    training.train(
        config, splits, {"sha256": {"fixture": "abc"}}, tmp_path / "metrics.json", 100, 100, 42
    )
    model, version = classical(config)
    assert model.predict(["excellent love"])[0] == 2
    assert 0.25 <= version["temperature"] <= 5


def test_outbox_retry_and_feedback(tmp_path):
    config = AISettings(root=tmp_path)
    store = Warehouse(tmp_path)
    store.migrate()
    values = Intelligence(config).infer(
        preview("The camera is excellent, but the battery life is awful.")
    )
    aspect = next(row for row in values if row.task == "aspects")
    assert {(a["aspect"], a["label"]) for a in aspect.output["items"]} == {
        ("battery", "negative"),
        ("camera", "positive"),
    }
    store.stage(values, "test")

    def fail(*_):
        raise RuntimeError("simulated broker interruption")

    with pytest.raises(RuntimeError):
        store.flush("test", fail)
    published = []
    assert store.flush("test", lambda rows, _: published.extend(rows)) == len(values)
    assert store.flush("test") == 0
    assert {item["prediction_id"] for item in published} == {p.prediction_id for p in values}
    assert pq.ParquetFile(next(tmp_path.rglob("*.parquet"))).metadata.num_rows == len(values)
    sent = next(row for row in values if row.task == "sentiment")
    assert len(store.feedback(sent.prediction_id, "neutral")) == 64
    assert store.list("sentiment")[0]["label"] == sent.label


def test_cosine_and_clustering(tmp_path):
    engine = Intelligence(AISettings(root=tmp_path))
    base = engine.infer(preview("These are findings about cloud deployment"))[0]
    store = Warehouse(tmp_path)
    store.migrate()
    vector = [1.0] + [0.0] * 383
    inputs = [
        base.model_copy(
            update={
                "task": "embedding",
                "revision": "test",
                "prediction_id": f"{i:064x}",
                "event_id": f"{i:064x}",
                "output": {"vector": vec},
            }
        )
        for i, vec in enumerate(
            [vector, [0.98, 0.05] + [0.0] * 382, [-1.0] + [0.0] * 383, [-0.98, 0.05] + [0.0] * 382]
        )
    ]
    store.stage(inputs)
    assert store.search(vector, "test", limit=1)[0]["event_id"] == "0" * 64
    assert len(analytics.discover(store.list("embedding"), 2)["clusters"]) == 2


def test_time_series_and_calibration():
    series = analytics.fixture_series()
    assert {60, 74} <= {row["index"] for row in analytics.anomalies(series)}
    assert analytics.forecast(series)["rolling_test"] >= 20
    drift = analytics.drift([{"label": "a"}] * 25, [{"label": "b"}] * 25)
    assert drift["metrics"]["label"]["flag"]
    probabilities = np.array([[0.8, 0.1, 0.1], [0.1, 0.8, 0.1]])
    assert training.calibration(probabilities, [0, 1])["ece"] == pytest.approx(0.2)


def test_openapi_validation():
    schema = create_app().openapi()
    assert "/predict/{task}" in schema["paths"]
    assert schema["components"]["schemas"]["Text"]["properties"]["text"]["maxLength"] == 8000


@pytest.mark.ai_models
def test_pinned_cached_models():
    if os.getenv("LIVELENS_TEST_AI_MODELS") != "1":
        pytest.skip("Set LIVELENS_TEST_AI_MODELS=1 after downloading the model revisions")
    models = Pretrained(AISettings(root=Path("data/ai")))
    assert models.sentiment(["The service was excellent."]).shape == (1, 3)
    assert len(models.embeddings(["Electric vehicle charging"])[0]) == 384
    assert all("label" in entry for entry in models.emotions(["I love this!"])[0])
    assert models.entities("Microsoft announced new cloud services in Seattle.")


def test_contract_schema_exports_json():
    values = Intelligence(AISettings(root=Path("data/nonexistent-fixture-root"))).infer(
        preview("The cloud computing service works, but charging is slow.")
    )
    assert json.loads(values[0].model_dump_json())["enrichment_schema_version"] == "1.0"
