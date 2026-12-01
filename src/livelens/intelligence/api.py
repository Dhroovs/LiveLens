"""Internal loopback intelligence API and low-cardinality telemetry."""

import json
from datetime import UTC, date, datetime
from os import getenv
from pathlib import Path
from threading import Lock, Semaphore
from time import perf_counter

from fastapi import FastAPI, HTTPException, Query, Request, Response
from starlette.responses import StreamingResponse

from livelens.intelligence.copilot import ChatRequest, ChatResponse, Copilot
from livelens.intelligence.dashboard import Dashboard, summarize
from livelens.intelligence.operations import (
    AnalyticsRequest,
    Chart,
    QueryResult,
    analytics,
    graph,
    publish_interval,
    quality,
)
from livelens.intelligence.retrieval import Hit, Index, SearchRequest
from livelens.intelligence.workflow import ResearchRequest, ResearchResult, research


def create_app(root: Path | None = None) -> FastAPI:
    root = root or Path(getenv("LIVELENS_PHASE4_ROOT", "data/phase4"))
    app = FastAPI(title="LiveLens intelligence operations", version="1.0")
    copilot = Copilot()
    gate = Semaphore(1)
    snapshot_lock = Lock()
    metrics_lock = Lock()
    cached: tuple[str, Index] | None = None
    metrics: dict[tuple[str, int], list[float]] = {}

    def index(version: str | None = None) -> Index:
        nonlocal cached
        with snapshot_lock:
            try:
                current = version or json.loads((root / "current.json").read_bytes())["version"]
                if cached is None or cached[0] != current:
                    cached = current, Index.load(root, current)
                return cached[1]
            except (OSError, ValueError, KeyError) as exc:
                raise HTTPException(503, "Evidence snapshot unavailable") from exc

    @app.middleware("http")
    async def track(request: Request, call_next):
        started = perf_counter()
        response = await call_next(request)
        route = request.scope.get("route")
        if route is not None and route.path.startswith("/api/v1/"):
            with metrics_lock:
                stats = metrics.setdefault((route.path, response.status_code), [0, 0])
                stats[0] += 1
                stats[1] += perf_counter() - started
        return response

    @app.get("/metrics", include_in_schema=False)
    def prometheus() -> Response:
        lines = [
            "# TYPE livelens_phase4_requests_total counter",
            "# TYPE livelens_phase4_request_seconds_sum counter",
        ]
        with metrics_lock:
            for (path, code), (count, duration) in sorted(metrics.items()):
                labels = f'{{route="{path}",status="{code}"}}'
                lines.extend(
                    [
                        f"livelens_phase4_requests_total{labels} {int(count)}",
                        f"livelens_phase4_request_seconds_sum{labels} {duration:.9f}",
                    ]
                )
        return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")

    @app.get("/api/v1/dashboard")
    def dashboard(
        topic: str | None = Query(None, max_length=255), limit: int = Query(20, ge=1, le=100)
    ) -> Dashboard:
        return summarize(index(), topic, limit)

    @app.get("/api/v1/system/health")
    def health() -> dict:
        return {
            "status": "ready",
            "snapshot": index().version,
            "generation_configured": copilot.provider is not None,
        }

    @app.post("/api/v1/search/hybrid", response_model=list[Hit])
    def search(body: SearchRequest, version: str | None = None) -> list[Hit]:
        try:
            return index(version).search(body)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/v1/copilot/chat")
    def chat(body: ChatRequest) -> ChatResponse:
        if not gate.acquire(blocking=False):
            raise HTTPException(429, "Copilot is busy")
        try:
            return copilot.ask(index(), body)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            gate.release()

    @app.post("/api/v1/copilot/research")
    def research_workflow(body: ResearchRequest) -> ResearchResult:
        if not gate.acquire(blocking=False):
            raise HTTPException(429, "Copilot is busy")
        try:
            return research(index(), copilot, body)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            gate.release()

    @app.post("/api/v1/copilot/stream")
    def stream(body: ChatRequest) -> StreamingResponse:
        result = chat(body)
        return StreamingResponse(
            iter(
                [f"event: answer\ndata: {result.model_dump_json()}\n\nevent: done\ndata: {{}}\n\n"]
            ),
            media_type="text/event-stream",
        )

    @app.post("/api/v1/analytics/query")
    def query(body: AnalyticsRequest) -> QueryResult:
        try:
            return analytics(index(), body)
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/v1/analytics/chart")
    def chart(body: AnalyticsRequest) -> Chart:
        result = query(body)
        return Chart(kind="line" if result.intent == "timeline" else "bar", values=result.rows)

    @app.get("/api/v1/knowledge-graph")
    def relationships(limit: int = Query(30, ge=1, le=100)) -> list[dict]:
        return graph(index(), limit)

    @app.get("/api/v1/quality/overview")
    def overview():
        return quality(index(), datetime.now(UTC))

    @app.post("/api/v1/reports/generate")
    def report(start: date, end: date) -> dict:
        try:
            return publish_interval(index(), root, start, end)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/v1/reports/{report_id}")
    def read_report(report_id: str) -> dict:
        if len(report_id) != 64 or any(c not in "0123456789abcdef" for c in report_id):
            raise HTTPException(404, "Report unavailable")
        try:
            return json.loads((root / "reports" / f"{report_id}.json").read_bytes())
        except FileNotFoundError as exc:
            raise HTTPException(404, "Report unavailable") from exc

    return app
