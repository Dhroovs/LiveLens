"""Summarize measured Silver rows and export Phase 2 visuals."""

import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from livelens.streaming.silver import SCHEMA


def export(silver, output, benchmark=None):
    import matplotlib.pyplot as plt

    files = sorted(silver.rglob("*.parquet"))
    if not files:
        raise ValueError("No Silver Parquet files were found")
    columns = [
        "event_id",
        "source",
        "event_time",
        "matched_topics",
        "internal_latency_ms",
        "is_synthetic",
        "event_time_basis",
    ]
    frames = []
    for path in files:
        parquet = pq.ParquetFile(path)
        if not parquet.schema_arrow.equals(SCHEMA, check_metadata=False):
            raise ValueError("Silver contract/schema mismatch")
        frames.append(parquet.read(columns=columns).to_pandas())
    rows = pd.concat(frames, ignore_index=True)
    source = rows.source.value_counts()
    topics = Counter(topic for labels in rows.matched_topics for topic in labels)
    volume = rows.event_time.dt.floor("min").value_counts().sort_index()
    latency = rows.internal_latency_ms
    label = (
        "synthetic" if rows.is_synthetic.all() else "mixed" if rows.is_synthetic.any() else "live"
    )
    figure, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    figure.suptitle(f"LiveLens Silver analysis | {label} | {len(rows):,} events")
    source.plot.bar(ax=axes[0, 0], color="#007AFF", rot=0)
    axes[0, 0].set_title("Source distribution")
    axes[0, 0].set_xlabel("")
    ordered_topics = list(reversed(topics.most_common()))
    axes[0, 1].barh(
        [label for label, _ in ordered_topics],
        [count for _, count in ordered_topics],
        color="#14B8A6",
    )
    axes[0, 1].set_title("Matched topics")
    axes[1, 0].bar(range(len(volume)), volume.values, color="#8B5CF6")
    axes[1, 0].set_title("Volume by observed UTC minute")
    tick_step = max(1, (len(volume) + 7) // 8)
    axes[1, 0].set_xticks(
        range(0, len(volume), tick_step), volume.index[::tick_step].strftime("%b %d\n%H:%M")
    )
    axes[1, 0].tick_params(axis="x", labelsize=8)
    axes[1, 1].hist(latency, bins=20, color="#007AFF")
    axes[1, 1].set_title("Broker timestamp to Spark batch start")
    axes[1, 1].set_xlabel("Milliseconds")
    output.mkdir(parents=True, exist_ok=True)
    figure.savefig(output / "silver-analysis.png", dpi=150)
    plt.close(figure)
    result = {
        "dataset": label,
        "records": len(rows),
        "duplicate_ids": int(rows.event_id.duplicated().sum()),
        "artifact_bytes": sum(path.stat().st_size for path in files),
        "sources": source.to_dict(),
        "topics": dict(topics),
        "event_time_basis": rows.event_time_basis.value_counts().to_dict(),
        "latency_ms": latency.describe(percentiles=[0.5, 0.95, 0.99]).to_dict(),
    }
    (output / "silver-analysis.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    if benchmark:
        paths = [benchmark] if isinstance(benchmark, Path) else benchmark
        measured = [
            row for path in paths for row in json.loads(path.read_text(encoding="utf-8"))["results"]
        ]
        labels = [
            f"{r['sent']:,} @ {r['configured_rate']:g}/s"
            if r["configured_rate"]
            else f"{r['sent']:,} unrestricted"
            for r in measured
        ]
        figure, axes = plt.subplots(1, 2, figsize=(10, 4.5), layout="constrained")
        axes[0].bar(labels, [r["completed_events_per_second"] for r in measured], color="#14B8A6")
        axes[0].set_title("Completed throughput")
        axes[0].set_ylabel("Events per second")
        axes[1].bar(labels, [r["p95_ms"] / 1000 for r in measured], color="#8B5CF6")
        axes[1].set_title("P95 broker-to-processing latency")
        axes[1].set_ylabel("Seconds")
        for axis in axes:
            axis.tick_params(axis="x", rotation=20)
        figure.savefig(output / "streaming-benchmark.png", dpi=150)
        plt.close(figure)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("silver", type=Path)
    parser.add_argument("--output", type=Path, default=Path("reports/phase2"))
    parser.add_argument("--benchmark", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps(export(args.silver, args.output, args.benchmark), indent=2))
