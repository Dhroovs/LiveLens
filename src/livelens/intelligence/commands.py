"""Phase 4 CLI registration and local entry points."""

import argparse
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path


def register(commands: argparse._SubParsersAction) -> None:
    phase = commands.add_parser("intelligence", help="Evidence, analytics and operations")
    phase.add_argument("--root", type=Path, default=Path("data/phase4"))
    phase.add_argument("--version", help="Use an addressed snapshot for read commands")
    actions = phase.add_subparsers(dest="action", required=True)
    for name in (
        "doctor",
        "index",
        "search",
        "ask",
        "query",
        "quality",
        "report",
        "graph",
        "serve",
    ):
        action = actions.add_parser(name)
        if name in {"search", "ask", "query"}:
            action.add_argument("query")
        if name == "index":
            action.add_argument("archive", type=Path)
        if name == "report":
            action.add_argument("start", type=date.fromisoformat)
            action.add_argument("end", type=date.fromisoformat)


def run(args: argparse.Namespace, emit: Callable) -> int:
    from livelens.intelligence.copilot import ChatRequest, Copilot
    from livelens.intelligence.operations import (
        AnalyticsRequest,
        analytics,
        graph,
        publish_interval,
        quality,
    )
    from livelens.intelligence.retrieval import Index, SearchRequest

    if args.action == "serve":
        import uvicorn

        from livelens.intelligence.api import create_app

        uvicorn.run(create_app(args.root), host="127.0.0.1", port=8094, limit_concurrency=16)
        return 0
    if args.action == "index":
        index = Index.from_archive(args.archive)
        result = quality(index, datetime.now(UTC))
        if not result.healthy:
            emit(result.model_dump(mode="json"))
            return 1
        index.save(args.root)
        emit({"snapshot": index.version, "chunks": len(index.rows)})
        return 0
    if args.action == "doctor":
        emit(
            {
                "snapshot_available": (args.root / "current.json").is_file(),
                "generation_configured": Copilot().provider is not None,
            }
        )
        return 0
    index = Index.load(args.root, args.version)
    if args.action == "search":
        emit([hit.model_dump(mode="json") for hit in index.search(SearchRequest(query=args.query))])
    elif args.action == "ask":
        emit(Copilot().ask(index, ChatRequest(query=args.query)).model_dump(mode="json"))
    elif args.action == "query":
        emit(analytics(index, AnalyticsRequest(query=args.query)).model_dump(mode="json"))
    elif args.action == "quality":
        result = quality(index, datetime.now(UTC))
        emit(result.model_dump(mode="json"))
        return int(not result.healthy)
    elif args.action == "report":
        emit(publish_interval(index, args.root, args.start, args.end))
    elif args.action == "graph":
        emit(graph(index))
    return 0
