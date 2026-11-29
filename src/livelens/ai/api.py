"""Loopback-first inference and review service for the model laboratory."""

from functools import lru_cache
from typing import Literal

import anyio
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from livelens.ai.config import settings
from livelens.ai.inference import Intelligence, Prediction
from livelens.ai.models import catalogue, model_path
from livelens.ai.store import Warehouse
from livelens.ai.text import clean
from livelens.schema import normalize, utc_now


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class Search(Text):
    limit: int = Field(5, ge=1, le=30)
    source: str | None = None
    topic: str | None = None


class Feedback(BaseModel):
    prediction_id: str = Field(pattern="^[0-9a-f]{64}$")
    correction: str = Field(min_length=1, max_length=120)
    note: str = Field("", max_length=500)


def preview(text):
    from hashlib import sha256

    value = clean(text)
    if not value:
        raise ValueError("Text must contain usable content")
    return normalize(
        "simulator",
        {
            "source_record_id": sha256(value.encode()).hexdigest(),
            "event_type": "synthetic",
            "title": value[:5000],
            "published_at": utc_now(),
            "source_metadata": {"fixture": "user-model-probe"},
        },
        {},
    )


def create_app():
    config = settings()
    app = FastAPI(title="LiveLens internal intelligence", version="1.0")
    limiter = anyio.CapacityLimiter(1)

    @lru_cache(maxsize=1)
    def runner():
        return Intelligence(config)

    def db():
        store = Warehouse(config.root)
        store.migrate()
        return store

    async def bounded(operation):
        try:
            with anyio.fail_after(20):
                return await anyio.to_thread.run_sync(operation, limiter=limiter)
        except TimeoutError as exc:
            raise HTTPException(504, "Inference deadline exceeded") from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/health")
    def health():
        return {"status": "ready", "profile": config.profile}

    @app.get("/models")
    def models():
        return {
            key: {**entry, "cached": (model_path(config, key) / entry["weight"]).is_file()}
            for key, entry in catalogue().items()
            if isinstance(entry, dict)
        }

    @app.post("/predict/{task}", response_model=list[Prediction])
    async def predict(task: Literal["sentiment", "emotions", "aspects", "entities"], body: Text):
        rows = await bounded(
            lambda: [r for r in runner().infer(preview(body.text)) if r.task == task]
        )
        if not rows:
            raise HTTPException(503, "Task is unavailable for this profile or language")
        return rows

    @app.post("/embeddings")
    async def embeddings(body: Text):
        return await bounded(
            lambda: {
                "revision": catalogue()["embedding"]["revision"],
                "vector": runner().pretrained.embeddings([clean(body.text)])[0],
            }
        )

    @app.post("/search/semantic")
    async def search(body: Search):
        def execute():
            vector = runner().pretrained.embeddings([clean(body.text)])[0]
            store = db()
            try:
                return store.search(
                    vector,
                    catalogue()["embedding"]["revision"],
                    body.limit,
                    body.source,
                    body.topic,
                )
            finally:
                store.engine.dispose()

        return await bounded(execute)

    @app.post("/feedback", status_code=201)
    async def feedback(body: Feedback):
        def execute():
            store = db()
            try:
                return {
                    "feedback_id": store.feedback(body.prediction_id, body.correction, body.note)
                }
            finally:
                store.engine.dispose()

        return await bounded(execute)

    @app.get("/experiments")
    def experiments():
        from livelens.ai.training import tracking

        return [
            {"name": item.name, "id": item.experiment_id}
            for item in tracking(config.root).MlflowClient().search_experiments()
        ]

    @app.get("/monitoring/drift")
    def monitoring():
        import json

        path = config.root / "latest-drift.json"
        if not path.is_file():
            raise HTTPException(404, "Run the drift report first")
        return json.loads(path.read_text(encoding="utf-8"))

    return app
