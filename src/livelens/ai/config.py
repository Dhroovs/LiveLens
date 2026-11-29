"""Runtime configuration for the independent intelligence worker."""

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class AISettings(BaseModel):
    root: Path = Path("data/ai")
    min_confidence: float = Field(0.6, ge=0, le=1)
    batch_size: int = Field(32, ge=1, le=128)
    max_chars: int = Field(4000, ge=64, le=8000)
    threads: int = Field(2, ge=1, le=8)
    profile: Literal["lightweight", "balanced", "advanced", "research"] = "lightweight"


def load_yaml(name: str) -> dict:
    root = Path(os.getenv("LIVELENS_CONFIG_DIR", "configs"))
    return yaml.safe_load((root / f"{name}.yaml").read_text(encoding="utf-8"))


def settings() -> AISettings:
    data = load_yaml("inference")
    for key in AISettings.model_fields:
        value = os.getenv(f"LIVELENS_AI_{key.upper()}")
        if value is not None:
            data[key] = value
    return AISettings.model_validate(data)
