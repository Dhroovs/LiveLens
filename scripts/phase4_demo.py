"""Reproduce the offline evidence, evaluation and reliability demonstration."""

import argparse
import json
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from livelens.intelligence.copilot import ChatRequest, Copilot
from livelens.intelligence.operations import (
    AnalyticsRequest,
    analytics,
    graph,
    publish_interval,
    quality,
)
from livelens.intelligence.retrieval import Index, SearchRequest
from livelens.intelligence.workflow import ResearchRequest, research
from livelens.schema import normalize

FIXTURES = [
    ("semiconductor", "Chip fabrication", "The chip factory opened in Arizona."),
    ("energy", "Solar power", "Solar panels supplied 40 megawatts."),
    ("transit", "Rail service", "The new railway opened on Monday."),
    ("software", "Software update", "The latest release adds support for local backups."),
    ("energy", "Wind power", "A new wind farm delivered 15 megawatts."),
]
CASES = [
    ("Where did the chip factory open?", "semiconductor", "Arizona"),
    ("How many megawatts did solar panels supply?", "energy", "40"),
    ("When did the new railway open?", "transit", "Monday"),
    ("What does the latest software release add?", "software", "backups"),
]


def fixture_archive(root: Path) -> Path:
    archive = root / "bronze"
    archive.mkdir(parents=True, exist_ok=True)
    with (archive / "fixture.jsonl").open("w", encoding="utf-8") as stream:
        for position, (topic, title, content) in enumerate(FIXTURES):
            event = normalize(
                "simulator",
                {
                    "source_record_id": f"phase4:{position}",
                    "title": title,
                    "content": content,
                    "event_type": "synthetic",
                    "source_metadata": {"fixture": "phase4"},
                    "published_at": "2026-01-01T12:00:00Z",
                },
                {topic: [title]},
            )
            event = event.model_copy(
                update={"ingested_at": datetime(2026, 1, 1, 12, 1, tzinfo=UTC)}
            )
            stream.write(event.model_dump_json() + "\n")
    return archive


def evaluate(index: Index) -> dict:
    results = {}
    variants = [("lexical", False), ("semantic", False), ("hybrid", False)]
    if index.reranker is not None:
        variants.append(("hybrid", True))
    for mode, rerank in variants:
        ranks, timings = [], []
        for _ in range(5):
            for question, topic, expected in CASES:
                started = perf_counter()
                hits = index.search(
                    SearchRequest(query=question, mode=mode, limit=3, rerank=rerank)
                )
                timings.append((perf_counter() - started) * 1000)
                ranks.append(
                    next(
                        (
                            rank
                            for rank, hit in enumerate(hits, 1)
                            if hit.evidence.topic == topic
                            and expected.casefold() in hit.evidence.excerpt.casefold()
                        ),
                        0,
                    )
                )
        results["hybrid_reranked" if rerank else mode] = {
            "hit_rate_at_3": sum(bool(rank) for rank in ranks) / len(ranks),
            "mrr_at_3": sum(1 / rank for rank in ranks if rank) / len(ranks),
            "median_ms": median(timings),
            "calls": len(timings),
        }
    return results


def demo(root: Path) -> dict:
    index = Index.from_archive(fixture_archive(root))
    index.save(root)
    index = Index.load(root, index.version)
    copilot = Copilot()
    answers = []
    for question, topic, expected in CASES:
        started = perf_counter()
        result = copilot.ask(index, ChatRequest(query=question, limit=3))
        answers.append(
            {
                "question": question,
                "status": result.status,
                "answer": result.answer,
                "model": result.model,
                "citation_count": len(result.citations),
                "expected_answer_substring": expected,
                "answer_match": expected.casefold() in result.answer.casefold(),
                "relevant_citation": any(
                    hit.evidence.topic == topic
                    and expected.casefold() in hit.evidence.excerpt.casefold()
                    for hit in result.citations
                ),
                "elapsed_ms": (perf_counter() - started) * 1000,
            }
        )
    research_result = research(
        index,
        Copilot(),
        ResearchRequest(query="Solar panels", topics=["energy", "software"]),
    )
    blocked = False
    try:
        analytics(index, AnalyticsRequest(query="select * from sqlite_master"))
    except ValueError:
        blocked = True
    return {
        "snapshot": index.version,
        "embedding_revision": index.embedding_revision,
        "retrieval": evaluate(index),
        "answers": answers,
        "quality": quality(index, datetime(2026, 1, 2, tzinfo=UTC)).model_dump(mode="json"),
        "controlled_quality_failure": quality(index, datetime(2025, 1, 1, tzinfo=UTC)).model_dump(
            mode="json"
        ),
        "chart_series": analytics(index, AnalyticsRequest(query="top topics")).model_dump(
            mode="json"
        ),
        "sql_injection_rejected": blocked,
        "research_steps": research_result.steps,
        "graph_edges": len(graph(index)),
        "report": publish_interval(index, root, date(2026, 1, 1), date(2026, 1, 2)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="data", prefix="phase4-demo-") as path:
        result = demo(args.root or Path(path))
    payload = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload)


if __name__ == "__main__":
    main()
