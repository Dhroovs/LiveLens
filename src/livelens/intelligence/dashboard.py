"""Read-only dashboard projection over the current evidence snapshot."""

from collections import Counter
from datetime import datetime

from pydantic import BaseModel
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from livelens.intelligence.retrieval import Evidence, Index


class DashboardEvent(BaseModel):
    id: str
    title: str
    topic: str
    source: str
    observed_at: datetime
    sentiment: str
    url: str | None


class Dashboard(BaseModel):
    snapshot: str
    freshness: datetime | None
    total: int
    events: list[DashboardEvent]
    topics: dict[str, int]
    sources: dict[str, int]
    sentiment: dict[str, int]
    timeline: dict[str, int]
    selected_topic: str | None


def summarize(index: Index, topic: str | None = None, limit: int = 20) -> Dashboard:
    events: dict[str, Evidence] = {}
    for row in index.rows:
        if row.chunk == 0 and (topic is None or row.topic == topic):
            events[row.event_id] = row
    ordered = sorted(events.values(), key=lambda row: (row.observed_at, row.event_id), reverse=True)
    analyzer = SentimentIntensityAnalyzer()
    labels: Counter[str] = Counter({"positive": 0, "neutral": 0, "negative": 0})
    recent = []
    for row in ordered:
        score = analyzer.polarity_scores(f"{row.title}. {row.excerpt}")["compound"]
        label = "positive" if score >= 0.05 else "negative" if score <= -0.05 else "neutral"
        labels[label] += 1
        if len(recent) < limit:
            recent.append(
                DashboardEvent(
                    id=row.event_id,
                    title=row.title,
                    source=row.source,
                    topic=row.topic,
                    observed_at=row.observed_at,
                    sentiment=label,
                    url=str(row.url) if row.url else None,
                )
            )
    return Dashboard(
        snapshot=index.version,
        freshness=index.freshness,
        total=len(events),
        events=recent,
        topics=dict(Counter(row.topic for row in ordered).most_common()),
        sources=dict(Counter(row.source for row in ordered).most_common()),
        sentiment=dict(labels),
        timeline=dict(
            sorted(Counter(row.observed_at.date().isoformat() for row in ordered).items())
        ),
        selected_topic=topic,
    )
