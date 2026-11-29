"""Measure MiniLM batch encoding and review synthetic paraphrase pairs."""

import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

import numpy as np

from livelens.ai.config import settings
from livelens.ai.fixtures import TEXTS
from livelens.ai.models import Pretrained, catalogue
from livelens.ai.training import log_result

PAIRS = (
    (
        "AI tools are too costly for a student.",
        "The price of AI software is too high for students.",
        True,
    ),
    ("The electric car charger is broken.", "The EV charging station no longer works.", True),
    (
        "Cloud storage permissions are too broad.",
        "Excessive access rights expose cloud backups.",
        True,
    ),
    (
        "The electric car charger is broken.",
        "Electric car battery production uses less lithium.",
        False,
    ),
    ("The price of AI tools is too high.", "AI tools now support image editing.", False),
    ("Cloud security policies are confusing.", "Cloud storage volume grew this quarter.", False),
)


def run(output: Path):
    config = settings()
    models = Pretrained(config)
    before = perf_counter()
    models.load("embedding")
    load_seconds = perf_counter() - before
    texts = [text for group in TEXTS.values() for text in group]
    measures = []
    for size in (1, 16, 128):
        values = [f"{texts[index % len(texts)]} Case {index}." for index in range(size)]
        timings = []
        for _ in range(3):
            before = perf_counter()
            vectors = models.load("embedding").encode(
                values,
                normalize_embeddings=True,
                batch_size=config.batch_size,
                show_progress_bar=False,
            )
            timings.append(perf_counter() - before)
        measures.append(
            {
                "texts": size,
                "mean_seconds": mean(timings),
                "embeddings_per_second": size / mean(timings),
                "float32_bytes": int(vectors.nbytes),
            }
        )
    threshold = 0.75
    pairs = models.embeddings([text for left, right, _ in PAIRS for text in (left, right)])
    rows = [
        {
            "pair": index + 1,
            "same_claim": expected,
            "cosine": float(np.dot(pairs[index * 2], pairs[index * 2 + 1])),
        }
        for index, (_, _, expected) in enumerate(PAIRS)
    ]
    agreement = mean((row["cosine"] >= threshold) == row["same_claim"] for row in rows)
    result = {
        "revision": catalogue()["embedding"]["revision"],
        "model_load_seconds": load_seconds,
        "maximum_batch": config.batch_size,
        "batch_timings": measures,
        "data": "authored synthetic examples",
        "threshold": threshold,
        "paraphrase_threshold_agreement": agreement,
        "pairs": rows,
    }
    result["run_id"] = log_result(config, "embedding-benchmark", {"threshold": threshold}, result)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("reports/phase3/embedding-performance.json")
    )
    print(json.dumps(run(parser.parse_args().output), indent=2))
