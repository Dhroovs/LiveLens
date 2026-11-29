"""Versioned contract for validated Bronze events."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

Source = Literal["hackernews", "rss", "reddit", "simulator"]


def utc_now():
    return datetime.now(UTC)


def digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    event_id: str = Field(pattern="^[0-9a-f]{64}$")
    schema_version: Literal["1.0"]
    source: Source
    source_record_id: str = Field(min_length=1, max_length=1024)
    event_type: Literal["post", "story", "article", "synthetic"]
    title: str = Field(min_length=1, max_length=5000)
    content: str | None = Field(default=None, max_length=20000)
    canonical_url: HttpUrl | None = None
    published_at: AwareDatetime | None = None
    ingested_at: AwareDatetime
    matched_topics: list[str]
    source_metadata: dict[str, Any]
    is_synthetic: bool = Field(strict=True)
    content_hash: str = Field(pattern="^[0-9a-f]{64}$")

    @field_validator("published_at", "ingested_at", mode="before")
    @classmethod
    def datetime_format(cls, value):
        if value is not None and (
            not isinstance(value, (datetime, str)) or isinstance(value, str) and "T" not in value
        ):
            raise ValueError("Expected an ISO 8601 timestamp with a time zone")
        return value

    @field_validator("published_at", "ingested_at")
    @classmethod
    def normalize_utc(cls, value):
        return value.astimezone(UTC) if value else None

    @model_validator(mode="after")
    def check_identity(self):
        if self.event_id != digest([self.source, self.source_record_id]):
            raise ValueError("Event ID does not match source identity")
        if self.content_hash != digest([self.title, self.content]):
            raise ValueError("Content hash does not match the event")
        if self.is_synthetic != (self.source == "simulator"):
            raise ValueError("Synthetic flag does not match the source")
        return self


def match_topics(text: str, topics: dict[str, list[str]]) -> list[str]:
    import re

    return [
        name
        for name, keywords in topics.items()
        if any(
            re.search(r"(?<!\w)" + re.escape(word.casefold()) + r"(?!\w)", text.casefold())
            for word in keywords
        )
    ]


def normalize(source: Source, payload: dict, topics: dict[str, list[str]]) -> Event:
    record_id = payload.get("source_record_id")
    title = payload.get("title")
    content = payload.get("content")
    record_id = record_id.strip() if isinstance(record_id, str) else record_id
    title = title.strip() if isinstance(title, str) else title
    content = content.strip() if isinstance(content, str) else content
    return Event.model_validate(
        {
            "schema_version": "1.0",
            **payload,
            "source": source,
            "source_record_id": record_id,
            "title": title,
            "content": content,
            "event_id": digest([source, record_id]),
            "content_hash": digest([title, content]),
            "ingested_at": utc_now(),
            "is_synthetic": source == "simulator",
            "matched_topics": match_topics(f"{title} {content or ''}", topics),
        }
    )
