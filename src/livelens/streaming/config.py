"""Validated configuration for Kafka, Spark and the serving database."""

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import URL


class StreamSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bootstrap: str = "127.0.0.1:9092"
    prefix: str = Field("livelens", pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,64}$")
    partitions: int = Field(3, ge=1, le=16)
    retention_ms: int = Field(259200000, ge=60000)
    timeout_ms: int = Field(12000, ge=3000, le=25000)
    batch_messages: int = Field(250, ge=1, le=10000)
    max_offsets: int = Field(2000, ge=1, le=10000)
    trigger: str = Field("5 seconds", pattern=r"^[1-9][0-9]* seconds?$")
    watermark: str = Field("10 minutes", pattern=r"^[1-9][0-9]* (seconds?|minutes?|hours?)$")
    shuffle_partitions: int = Field(3, ge=1, le=32)
    master: str = "local[2]"
    root: Path = Path("data/streaming")
    silver_bucket: str = ""
    jdbc_version: str = "42.7.9"

    def topic(self, name: str) -> str:
        path = "metrics.pipeline" if name == "metrics" else f"events.{name}"
        return f"{self.prefix}.{path}.v1"

    def checkpoint(self, query: str) -> Path:
        return self.root / "checkpoints" / self.prefix / query


def settings() -> StreamSettings:
    load_dotenv()
    path = Path(os.getenv("LIVELENS_CONFIG_DIR", "configs")) / "streaming.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key in StreamSettings.model_fields:
        override = os.getenv(f"LIVELENS_STREAM_{key.upper()}")
        if override is not None:
            config[key] = override
    return StreamSettings.model_validate(config)


def database_url() -> URL:
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise ValueError("Set POSTGRES_PASSWORD for the Phase 2 database")
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "livelens"),
        password=password,
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "livelens"),
    )
