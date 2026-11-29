"""Immutable evidence snapshots and bounded hybrid retrieval."""

import json
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from os import getenv
from pathlib import Path
from threading import Lock
from typing import Literal

import numpy as np
from pydantic import AwareDatetime, BaseModel, Field, HttpUrl
from sklearn.feature_extraction.text import TfidfVectorizer

from livelens.schema import Event
from livelens.storage import LocalSink

Mode = Literal["lexical", "semantic", "hybrid"]


def tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


class Evidence(BaseModel):
    event_id: str
    source: str
    topic: str
    observed_at: AwareDatetime
    title: str
    excerpt: str
    url: HttpUrl | None = None
    chunk: int = Field(ge=0)

    @property
    def id(self) -> str:
        return sha256(self.model_dump_json().encode()).hexdigest()[:24]


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    mode: Mode = "hybrid"
    source: str | None = Field(None, max_length=32)
    topic: str | None = Field(None, max_length=255)
    since: AwareDatetime | None = None
    until: AwareDatetime | None = None
    limit: int = Field(5, ge=1, le=10)
    rerank: bool = False


class Hit(BaseModel):
    id: str
    evidence: Evidence
    score: float
    rerank_score: float | None = None


def event_evidence(event: Event) -> list[Evidence]:
    text = event.content or ""
    words = str(text).split()[:600]
    starts = range(0, max(1, len(words)), 100)
    return [
        Evidence(
            event_id=event.event_id,
            source=event.source,
            topic=(event.matched_topics or ["unclassified"])[0],
            observed_at=(event.published_at or event.ingested_at).astimezone(UTC),
            title=event.title[:500],
            excerpt=" ".join(words[start : start + 120])[:1000],
            url=event.canonical_url,
            chunk=number,
        )
        for number, start in enumerate(starts)
    ]


class Index:
    def __init__(self, evidence: list[Evidence]) -> None:
        self.rows = sorted({row.id: row for row in evidence}.values(), key=lambda row: row.id)
        self.payload = json.dumps(
            {"schema": 1, "evidence": [row.model_dump(mode="json") for row in self.rows]},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        self.version = sha256(self.payload).hexdigest()
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        corpus = []
        for position, row in enumerate(self.rows):
            text = f"{row.title} {row.topic} {row.excerpt}"
            corpus.append(text)
            for token, count in Counter(tokens(text)).items():
                self.postings[token][position] = count
        self.encoder = None
        self.embedding_revision = None
        self.embedding_lock = Lock()
        if corpus and getenv("LIVELENS_PHASE4_DENSE") == "1":
            from livelens.ai.config import settings
            from livelens.ai.models import Pretrained, catalogue

            self.encoder = Pretrained(settings())
            self.embedding_revision = catalogue()["embedding"]["revision"]
            self.dense = np.asarray(self.encoder.embeddings(corpus), dtype=np.float32)
        self.reranker = None
        reranker_path = getenv("LIVELENS_PHASE4_RERANKER")
        if reranker_path:
            from livelens.intelligence.rerank import Reranker

            self.reranker = Reranker(Path(reranker_path))
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
        self.matrix = self.vectorizer.fit_transform(corpus) if corpus else None

    @classmethod
    def from_archive(cls, path: Path, maximum: int = 10000) -> "Index":
        evidence = []
        seen = set()
        for file in sorted(path.rglob("*.jsonl")):
            with file.open(encoding="utf-8") as stream:
                for line in stream:
                    event = Event.model_validate_json(line)
                    if event.event_id in seen:
                        continue
                    seen.add(event.event_id)
                    if len(seen) > maximum:
                        raise ValueError("Archive exceeds index limit; select a narrower partition")
                    evidence.extend(event_evidence(event))
                    if len(evidence) > 15000:
                        raise ValueError("Archive exceeds chunk limit; select a narrower partition")
        if not evidence:
            raise ValueError("No events in the selected archive")
        return cls(evidence)

    def save(self, root: Path) -> None:
        sink = LocalSink(root)
        sink.write(f"snapshots/{self.version}.json", self.payload)
        sink.write("current.json", json.dumps({"version": self.version}).encode())

    @classmethod
    def load(cls, root: Path, version: str | None = None) -> "Index":
        version = version or json.loads((root / "current.json").read_bytes())["version"]
        if not re.fullmatch(r"[0-9a-f]{64}", version):
            raise ValueError("Invalid snapshot version")
        payload = (root / "snapshots" / f"{version}.json").read_bytes()
        if sha256(payload).hexdigest() != version:
            raise ValueError("Evidence snapshot digest mismatch")
        data = json.loads(payload)
        if data["schema"] != 1:
            raise ValueError("Unsupported evidence schema")
        return cls([Evidence.model_validate(row) for row in data["evidence"]])

    def search(self, request: SearchRequest) -> list[Hit]:
        if request.since and request.until and request.since >= request.until:
            raise ValueError("since must precede until")
        candidates = {
            index
            for index, row in enumerate(self.rows)
            if (not request.source or row.source == request.source)
            and (not request.topic or row.topic == request.topic)
            and (not request.since or row.observed_at >= request.since)
            and (not request.until or row.observed_at < request.until)
        }
        lexical: Counter[int] = Counter()
        for token in sorted(set(tokens(request.query))):
            matches = self.postings.get(token, {})
            weight = 1 / (1 + len(matches))
            for index, count in matches.items():
                if index in candidates:
                    lexical[index] += weight * count / (1 + count)
        semantic = {}
        if self.encoder is not None and request.mode != "lexical":
            with self.embedding_lock:
                query_vector = self.encoder.embeddings([request.query])[0]
            semantic = {
                i: float(score)
                for i, score in enumerate(self.dense @ np.asarray(query_vector, dtype=np.float32))
                if i in candidates and score >= 0.25
            }
        elif self.matrix is not None and request.mode != "lexical":
            coordinates = (self.matrix @ self.vectorizer.transform([request.query]).T).tocoo()
            semantic = {
                int(i): float(score)
                for i, score in zip(coordinates.row, coordinates.data, strict=True)
                if i in candidates and score > 0.05
            }
        if request.mode == "hybrid":
            ranking: Counter[int] = Counter()
            for scores in (lexical, semantic):
                for rank, index in enumerate(sorted(scores, key=lambda i: (-scores[i], i)), 1):
                    ranking[index] += 1 / (60 + rank)
        else:
            ranking = lexical if request.mode == "lexical" else semantic
        if request.rerank and self.reranker is None:
            raise ValueError("Cross-encoder reranking is not configured")
        candidate_limit = 10 if request.rerank else request.limit
        hits = []
        seen = set()
        for index in sorted(ranking, key=lambda i: (-ranking[i], i)):
            row = self.rows[index]
            if row.event_id not in seen:
                hits.append(Hit(id=row.id, evidence=row, score=ranking[index]))
                seen.add(row.event_id)
            if len(hits) == candidate_limit:
                break
        if request.rerank:
            with self.embedding_lock:
                hits = self.reranker.rank(request.query, hits)
        return hits[: request.limit]

    @property
    def freshness(self) -> datetime | None:
        return max((row.observed_at for row in self.rows), default=None)
