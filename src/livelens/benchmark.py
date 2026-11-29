"""Measure deterministic local processing with isolated temporary datasets."""

import json
import math
import os
import platform
import statistics
import tempfile
import tracemalloc
from pathlib import Path
from time import perf_counter

from livelens.connectors import simulate
from livelens.engine import Engine
from livelens.schema import utc_now


def run(settings, sources, topics, sizes, output, memory=False):
    rows = []
    # Warm Arrow and the filesystem once before measuring a steady-state run.
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=settings.data_dir, prefix="benchmark-", ignore_cleanup_errors=True
    ) as warmup:
        local = settings.model_copy(update={"storage": "local", "data_dir": Path(warmup)})
        Engine(local, sources, topics).process("simulator", simulate(100, 42, "malformed", topics))
    for count in sizes:
        with tempfile.TemporaryDirectory(
            dir=settings.data_dir, prefix="benchmark-", ignore_cleanup_errors=True
        ) as temp:
            local = settings.model_copy(update={"storage": "local", "data_dir": Path(temp)})
            engine = Engine(local, sources, topics)
            if memory:
                tracemalloc.start()
            try:
                started = perf_counter()
                engine.process("simulator", simulate(count, 42, "malformed", topics), profile=True)
                elapsed = perf_counter() - started
                peak = tracemalloc.get_traced_memory()[1] if memory else None
            finally:
                if memory:
                    tracemalloc.stop()
            latency = sorted(engine.latencies)
            durable = sorted(engine.durable_latencies)
            rows.append(
                {
                    "generated_slots": count,
                    "records": engine.metrics["fetched"],
                    "seconds": round(elapsed, 4),
                    "events_per_second": round(engine.metrics["fetched"] / elapsed, 1),
                    "mean_validation_ms": round(statistics.mean(latency), 4),
                    "mean_durable_ms": round(statistics.mean(durable), 4),
                    "p95_durable_ms": round(durable[math.ceil(0.95 * len(durable)) - 1], 4),
                    "p95_validation_ms": round(latency[math.ceil(0.95 * len(latency)) - 1], 4),
                    "duplicates": engine.metrics["duplicates"],
                    "rejected": engine.metrics["rejected"],
                    "accepted": engine.metrics["accepted"],
                    "artifact_bytes": engine.metrics["bytes_written"],
                    "peak_python_bytes": peak,
                }
            )
    report = {
        "measured_at_utc": utc_now().isoformat(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
        "batch_size": settings.batch_size,
        "seed": 42,
        "scenario": "malformed",
        "backend": "local",
        "warmup_slots": 100,
        "results": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
