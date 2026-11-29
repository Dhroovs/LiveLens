"""Analyze a generated Phase 1 dataset and export figures and measured summaries."""

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib
import pandas as pd
import pyarrow.parquet as pq

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load(data):
    jsonl_files = sorted((data / "bronze").rglob("*.jsonl"))
    parquet_files = sorted((data / "bronze").rglob("*.parquet"))
    if not jsonl_files or not parquet_files:
        raise ValueError("Generate a local dataset before running analysis")
    rows = pd.concat([pd.read_json(path, lines=True) for path in jsonl_files], ignore_index=True)
    parquet = pd.concat(
        [pq.ParquetFile(path).read().to_pandas() for path in parquet_files], ignore_index=True
    )
    sizes = {
        "JSONL": sum(path.stat().st_size for path in jsonl_files),
        "Parquet": sum(path.stat().st_size for path in parquet_files),
    }
    return rows, parquet, sizes


def analyze(data, output):
    rows, parquet, sizes = load(data)
    if sorted(rows.event_id) != sorted(parquet.event_id):
        raise ValueError("JSONL and Parquet event IDs do not agree")
    output.mkdir(parents=True, exist_ok=True)
    published = pd.to_datetime(rows.published_at, utc=True, format="mixed")
    ingested = pd.to_datetime(rows.ingested_at, utc=True, format="mixed")
    delay = (ingested - published).dt.total_seconds().dropna()
    timeline = published.fillna(ingested).dt.floor("min").value_counts().sort_index()
    topics = rows.matched_topics.explode().value_counts()
    sources = rows.source.value_counts()
    quality = Counter()
    for path in (data / "quarantine").rglob("*.jsonl"):
        with path.open(encoding="utf-8") as handle:
            quality.update(json.loads(line)["error_category"] for line in handle if line.strip())
    dataset = (
        "Synthetic fixtures"
        if rows.is_synthetic.all()
        else "Mixed live and synthetic"
        if rows.is_synthetic.any()
        else "Live sources"
    )
    figure, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    figure.suptitle(f"LiveLens Phase 1 | {dataset} | {len(rows):,} accepted records")
    if not topics.empty:
        topics.sort_values().plot.barh(ax=axes[0, 0], color="#007AFF")
    axes[0, 0].set_title("Records by matched topic")
    axes[0, 0].set_ylabel("")
    axes[0, 1].plot(timeline.index, timeline.values, color="#8B5CF6")
    axes[0, 1].set_title("Records per minute by publication time")
    axes[0, 1].tick_params(axis="x", rotation=20)
    axes[0, 1].set_xlabel("UTC")
    axes[1, 0].bar(sizes.keys(), sizes.values(), color=["#14B8A6", "#007AFF"])
    axes[1, 0].set_title("Bronze storage size")
    axes[1, 0].set_ylabel("Bytes")
    labels = ["Accepted", "Quarantined", "Bronze duplicates"]
    bars = axes[1, 1].bar(
        labels,
        [len(rows), quality.total(), int(rows.event_id.duplicated().sum())],
        color=["#14B8A6", "#F59E0B", "#8B5CF6"],
    )
    axes[1, 1].bar_label(bars, padding=3)
    axes[1, 1].margins(y=0.12)
    axes[1, 1].set_title("Stored records and validation outcomes")
    figure.savefig(output / "ingestion-analysis.png", dpi=150)
    plt.close(figure)
    summary = {
        "dataset": dataset,
        "shape": list(rows.shape),
        "parquet_shape": list(parquet.shape),
        "schema": {column: str(dtype) for column, dtype in parquet.dtypes.items()},
        "missing_values": rows.isna().sum().to_dict(),
        "stored_duplicates": int(rows.event_id.duplicated().sum()),
        "sources": sources.to_dict(),
        "topics": topics.to_dict(),
        "quarantine": dict(quality),
        "publication_delay_seconds": (delay.describe().to_dict() if not delay.empty else {}),
        "size_bytes": sizes,
    }
    (output / "analysis.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("reports/phase1"))
    args = parser.parse_args()
    print(json.dumps(analyze(args.data, args.output), indent=2))
