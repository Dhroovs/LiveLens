"""Explicitly registered, bounded tools for research and reporting."""

from datetime import date

from pydantic import BaseModel, Field

from livelens.intelligence.copilot import ChatRequest, ChatResponse, Copilot
from livelens.intelligence.operations import Datum, observations
from livelens.intelligence.retrieval import Index


class ResearchRequest(ChatRequest):
    start: date | None = None
    end: date | None = None
    topics: list[str] = Field(default_factory=list, max_length=5)


class ResearchResult(BaseModel):
    response: ChatResponse
    steps: list[str]
    comparison: list[Datum]


def research(index: Index, copilot: Copilot, request: ResearchRequest) -> ResearchResult:
    if (request.start is None) != (request.end is None):
        raise ValueError("Comparison requires both interval boundaries")
    if request.start and request.end and not 1 <= (request.end - request.start).days <= 31:
        raise ValueError("Select a comparison interval of 1 to 31 days")
    counts = dict.fromkeys(request.topics, 0)
    for row in observations(index).values():
        day = row.observed_at.date()
        if row.topic in counts and (not request.start or request.start <= day < request.end):
            counts[row.topic] += 1
    answer = copilot.ask(index, request)
    return ResearchResult(
        response=answer,
        steps=["compare_topics", "retrieve_evidence", "compose_and_validate_citations"],
        comparison=[Datum(label=key, value=value) for key, value in counts.items()],
    )
