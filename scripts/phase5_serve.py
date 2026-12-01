"""Build an isolated synthetic workspace and serve the built UI on loopback."""

import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from livelens.intelligence.api import create_app
from livelens.intelligence.retrieval import Index, event_evidence
from livelens.schema import normalize

TOPICS = {
    "Artificial intelligence": (
        "Local AI model runs on laptops",
        "The faster, efficient release received excellent reviews.",
    ),
    "Clean energy": (
        "Solar facility reaches 40 megawatts",
        "The project expands renewable capacity.",
    ),
    "Digital privacy": (
        "Privacy update delays rollout",
        "Security researchers criticized the disappointing response.",
    ),
    "Developer tools": (
        "Backup support added to developer kit",
        "The reliable backups are a welcome improvement.",
    ),
    "Mobility": ("New electric rail service opens", "Service opened on Monday with six stops."),
}


def seed(root: Path) -> None:
    evidence = []
    origin = datetime(2026, 1, 1, 12, tzinfo=UTC)
    for day, count in enumerate([7, 12, 9, 17, 13, 21, 18]):
        for number in range(count):
            topic, (title, excerpt) = list(TOPICS.items())[(number + day) % len(TOPICS)]
            time = origin + timedelta(days=day, minutes=number * 9)
            event = normalize(
                "simulator",
                {
                    "source_record_id": f"phase5-{day}-{number}",
                    "title": title,
                    "content": excerpt,
                    "event_type": "synthetic",
                    "published_at": time,
                    "source_metadata": {"fixture": "phase5"},
                },
                {topic: [title]},
            )
            evidence.extend(event_evidence(event))
    Index(evidence).save(root)


def create_workspace(root: Path, web: Path) -> FastAPI:
    app = create_app(root)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def restrict_browser_requests(request: Request, call_next):
        origin = request.headers.get("origin")
        expected = f"{request.url.scheme}://{request.url.netloc}"
        if request.method == "POST" and origin is not None and origin != expected:
            return JSONResponse({"detail": "Cross-origin writes are disabled"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.mount("/", StaticFiles(directory=web, html=True), name="frontend")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/phase5/demo"))
    parser.add_argument("--existing-snapshot", action="store_true")
    parser.add_argument("--port", type=int, default=8085)
    args = parser.parse_args()
    web = Path("web/dist")
    if not (web / "index.html").is_file():
        parser.error("Build the frontend with npm ci and npm run build from web/")
    if not args.existing_snapshot:
        seed(args.root)
    app = create_workspace(args.root, web)
    uvicorn.run(app, host="127.0.0.1", port=args.port, limit_concurrency=32)


if __name__ == "__main__":
    main()
