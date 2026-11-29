"""Command-line entry points for LiveLens Phase 1."""

import argparse
import json
import logging
import signal
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

from livelens.config import load_config
from livelens.connectors import reddit_ready, simulate
from livelens.engine import Engine
from livelens.schema import Event, utc_now


class JsonLog(logging.Formatter):
    def format(self, record):
        fields = {
            "timestamp": utc_now().isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        fields.update(
            {
                key: getattr(record, key)
                for key in ("source", "operation", "duration_ms", "error_category", "event_id")
                if hasattr(record, key)
            }
        )
        return json.dumps(fields)


def print_json(data):
    print(json.dumps(data, indent=2, default=str))


def parser():
    root = argparse.ArgumentParser(description="LiveLens ingestion and streaming")
    commands = root.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Check runtime, configuration and storage")
    doctor.add_argument("--phase2", action="store_true", help="Probe Kafka, Java and PostgreSQL")
    commands.add_parser("sources", help="List source readiness and poll intervals")
    ingest = commands.add_parser("ingest", help="Poll public sources")
    ingest.add_argument("--source", choices=["all", "rss", "reddit", "hackernews"], default="all")
    mode = ingest.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Poll once (default)")
    mode.add_argument("--continuous", action="store_true")
    sim = commands.add_parser("simulate", help="Generate offline synthetic records")
    sim.add_argument("--count", type=int, default=1000)
    sim.add_argument("--seed", type=int, default=42)
    sim.add_argument(
        "--rate", type=float, help="Base events per second; default 100 in burst, 0 otherwise"
    )
    sim.add_argument(
        "--scenario", choices=["normal", "burst", "malformed", "recovery"], default="normal"
    )
    replay = commands.add_parser("replay", help="Replay archived Bronze JSONL events")
    replay.add_argument("path", nargs="?", type=Path)
    replay.add_argument("--source", choices=["rss", "reddit", "hackernews", "simulator"])
    for command in ("inspect", "quarantine"):
        query = commands.add_parser(command, help=f"Summarize the {command} dataset")
        query.add_argument("--limit", type=int, default=5, help="Maximum sample records")
    commands.add_parser("stats", help="Show persistent source and ingestion state")
    bench = commands.add_parser("benchmark", help="Measure the local offline pipeline")
    bench.add_argument("--sizes", nargs="+", type=int, default=[100, 1000, 10000, 100000])
    bench.add_argument("--output", type=Path, default=Path("reports/phase1/benchmark.json"))
    bench.add_argument("--memory", action="store_true", help="Trace Python allocations")
    export = commands.add_parser("schema", help="Export the Phase 1 event JSON Schema")
    export.add_argument("path", type=Path)
    for ingestion in (ingest, sim):
        ingestion.add_argument("--sink", choices=["archive", "kafka"], default="archive")
        ingestion.add_argument("--run-id", help="Optional correlation label for Kafka publication")
    # Parser registration imports only the standard library.
    from livelens.streaming.commands import register

    register(commands, replay, bench)
    from livelens.ai.commands import register as register_ai

    register_ai(commands)
    from livelens.intelligence.commands import register as register_intelligence

    register_intelligence(commands)
    return root


def objects(engine, prefix):
    if engine.settings.storage == "local":
        pattern = "**/*.jsonl"
        for path in sorted((engine.settings.data_dir / prefix).glob(pattern)):
            yield str(path), path.read_text(encoding="utf-8")
    else:
        sink = engine.sink
        for page in sink.client.get_paginator("list_objects_v2").paginate(
            Bucket=sink.bucket, Prefix=f"{prefix}/"
        ):
            for item in page.get("Contents", []):
                key = item["Key"]
                if key.endswith(".jsonl"):
                    body = sink.client.get_object(Bucket=sink.bucket, Key=key)["Body"]
                    with body:
                        yield key, body.read().decode("utf-8")


def query(engine, prefix, limit):
    counts = Counter()
    sample = []
    files = 0
    for _, data in objects(engine, prefix):
        files += 1
        for line in data.splitlines():
            if line.strip():
                row = json.loads(line)
                counts[row.get("error_category", row["source"])] += 1
                if len(sample) < limit:
                    sample.append(row)
    return {"files": files, "records": counts.total(), "counts": counts, "sample": sample}


def replay(engine, args):
    if args.path:
        paths = [args.path] if args.path.is_file() else sorted(args.path.rglob("*.jsonl"))
        if not paths:
            raise ValueError("No JSONL files found")
        files = ((str(path), path.read_text(encoding="utf-8")) for path in paths)
    else:
        files = objects(engine, "bronze")

    for name, data in files:
        from itertools import groupby

        partition = next(
            (
                part.removeprefix("source=")
                for part in name.replace("\\", "/").split("/")
                if part.startswith("source=")
            ),
            None,
        )

        def records(data=data, partition=partition):
            for line in data.splitlines():
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    record = line
                source = record.get("source") if isinstance(record, dict) else None
                known = {"simulator", "reddit", "hackernews", "rss"}
                yield (
                    args.source
                    or (
                        source
                        if isinstance(source, str) and source in known
                        else partition
                        if partition in known
                        else "unknown"
                    ),
                    record,
                )

        for source, group in groupby(records(), key=lambda entry: entry[0]):
            engine.process(source, (record for _, record in group), replay=True)
        if engine.stop.is_set():
            break


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLog())
    log = logging.getLogger("livelens")
    log.handlers[:] = [handler]
    log.setLevel(logging.INFO)
    try:
        return execute(args, cli)
    except ValidationError as exc:
        for error in exc.errors(include_url=False, include_context=False, include_input=False):
            field = ".".join(map(str, error["loc"])) or "configuration"
            print(f"LiveLens: {field}: {error['msg']}", file=sys.stderr)
        return 1
    except (ValueError, OSError, RuntimeError, TypeError) as exc:
        print(f"LiveLens: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - sanitize unexpected CLI errors
        print(
            f"LiveLens: {type(exc).__name__}. Check configuration and storage availability.",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        return 130


def execute(args, cli):
    if args.command == "intelligence":
        from livelens.intelligence.commands import run as intelligence

        return intelligence(args, print_json)
    if args.command == "ai":
        from livelens.ai.commands import run

        return run(args, print_json)
    from livelens.streaming.commands import run_command, selected

    if selected(args):
        return run_command(args, print_json)
    if args.command == "schema":
        args.path.parent.mkdir(parents=True, exist_ok=True)
        args.path.write_text(json.dumps(Event.model_json_schema(), indent=2), encoding="utf-8")
        return 0

    settings, sources, topics = load_config()
    source_status = {
        name: {
            "enabled": cfg.enabled,
            "interval_seconds": cfg.interval,
            "ready": cfg.enabled and (name != "reddit" or reddit_ready()),
        }
        for name, cfg in sources.items()
    }
    if args.command == "sources":
        print_json(source_status)
        return 0
    if args.command == "benchmark":
        from livelens.benchmark import run

        if any(size < 1 for size in args.sizes):
            cli.error("Benchmark sizes must be positive")
        print_json(run(settings, sources, topics, args.sizes, args.output, args.memory))
        return 0

    publisher_args = {}
    if getattr(args, "sink", None) == "kafka":
        from livelens.streaming.config import settings as stream_settings
        from livelens.streaming.kafka import Publisher

        stream = stream_settings()
        if args.run_id and len(args.run_id) > 128:
            cli.error("Run ID must be at most 128 characters")
        publisher_args = {
            "publisher": Publisher(stream),
            "publisher_target": f"{stream.bootstrap}/{stream.prefix}",
            "run_id": args.run_id or "",
        }
    engine = Engine(settings, sources, topics, **publisher_args)
    engine.sink.health()
    if args.command == "doctor":
        from importlib.metadata import version

        print_json(
            {
                "python": sys.version.split()[0],
                "config": "valid",
                "storage": settings.storage,
                "storage_ready": True,
                "dependencies": {
                    name: version(name)
                    for name in (
                        "pydantic",
                        "pyarrow",
                        "requests",
                        "boto3",
                        "praw",
                        "feedparser",
                        "PyYAML",
                    )
                },
                "sources": source_status,
                "simulator": "offline ready",
            }
        )
        return 0
    if args.command == "stats":
        print_json(engine.state.summary())
        return 0
    if args.command in ("inspect", "quarantine"):
        print_json(
            query(engine, "bronze" if args.command == "inspect" else "quarantine", args.limit)
        )
        return 0

    previous = signal.signal(signal.SIGINT, lambda *_: engine.stop.set())
    started = perf_counter()
    try:
        status = 0
        if args.command == "ingest":
            selected = [
                name
                for name, health in source_status.items()
                if health["ready"] and args.source in {"all", name}
            ]
            if not selected:
                raise ValueError("No selected sources are ready. Run livelens sources.")
            status = min(1, engine.poll(selected, args.continuous))
        elif args.command == "simulate":
            import math

            rate = args.rate if args.rate is not None else (100 if args.scenario == "burst" else 0)
            if args.count < 1 or rate < 0 or not math.isfinite(rate):
                cli.error("Count must be positive and rate must be finite and nonnegative")
            engine.process(
                "simulator",
                simulate(args.count, args.seed, args.scenario, topics, rate, engine.stop),
            )
        elif args.command == "replay":
            replay(engine, args)
        metrics = dict(engine.metrics)
        if engine.publisher is not None:
            metrics["run_id"] = engine.run_id
        metrics["events_per_second"] = metrics.get("fetched", 0) / (perf_counter() - started)
        delay_samples = metrics.get("publication_delay_samples", 0)
        if delay_samples:
            metrics["mean_publication_delay_seconds"] = (
                metrics["publication_delay_seconds"] / delay_samples
            )
        print_json(metrics)
        return 130 if engine.stop.is_set() else status
    finally:
        signal.signal(signal.SIGINT, previous)


if __name__ == "__main__":
    sys.exit(main())
