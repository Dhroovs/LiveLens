"""Load and validate deployment settings and source configuration."""

import os
from pathlib import Path
from typing import Annotated, Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter

Nonempty = Annotated[str, Field(min_length=1)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    storage: Literal["local", "minio"] = "local"
    data_dir: Path = Path("data")
    batch_size: int = Field(250, gt=0, le=10000)
    workers: int = Field(4, gt=0, le=32)
    timeout: float = Field(8, gt=0, le=120)
    attempts: int = Field(3, gt=0, le=8)


class SourceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = True
    interval: float = Field(gt=0)
    limit: int = Field(gt=0, le=500)
    feeds: dict[Nonempty, HttpUrl] = Field(default_factory=dict)
    subreddits: list[Nonempty] = Field(default_factory=list)
    filter_topics: bool = True


def load_config():
    load_dotenv()
    root = Path(os.getenv("LIVELENS_CONFIG_DIR", "configs"))

    def read(name):
        with (root / f"{name}.yaml").open(encoding="utf-8") as handle:
            return yaml.safe_load(handle)

    settings = read("settings")
    for key in ("storage", "data_dir", "batch_size", "workers", "timeout", "attempts"):
        override = os.getenv(f"LIVELENS_{key.upper()}")
        if override is not None:
            settings[key] = override
    sources = TypeAdapter(dict[Literal["reddit", "rss", "hackernews"], SourceSettings])
    topics = TypeAdapter(dict[Nonempty, Annotated[list[Nonempty], Field(min_length=1)]])
    return (
        Settings.model_validate(settings),
        sources.validate_python(read("sources")),
        topics.validate_python(read("topics")),
    )
