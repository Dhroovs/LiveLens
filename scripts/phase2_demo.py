"""Run a bounded Phase 2 synthetic demo with isolated topics and checkpoints."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa

from livelens.config import load_config
from livelens.connectors import simulate
from livelens.schema import normalize, utc_now
from livelens.streaming import database
from livelens.streaming.benchmark import completion
from livelens.streaming.config import database_url, settings
from livelens.streaming.kafka import Publisher, encode, envelope
from livelens.streaming.silver import Silver, reconcile


def command(*parts, **kwargs):
    return subprocess.run(parts, check=True, **kwargs)


def lens(*parts, **kwargs):
    return command(sys.executable, "-m", "livelens.cli", *parts, **kwargs)


def start(config, native, log_name, *options):
    log = config.root / log_name
    log.parent.mkdir(parents=True, exist_ok=True)
    if native:
        args = [sys.executable, "-m", "livelens.cli", "stream", "start", *options]
    else:
        args = [
            "docker",
            "compose",
            "--profile",
            "streaming",
            "run",
            "--rm",
            "--no-deps",
            "-e",
            f"LIVELENS_STREAM_PREFIX={config.prefix}",
            "-e",
            f"LIVELENS_STREAM_ROOT={config.root.as_posix()}",
            "spark",
            "python",
            "-m",
            "livelens.cli",
            "stream",
            "start",
            *options,
        ]
    with log.open("w", encoding="utf-8") as handle:
        worker = subprocess.Popen(args, stdout=handle, stderr=subprocess.STDOUT)
    return worker, log


def stop(worker, log):
    if worker.poll() is None:
        try:
            lens("stream", "stop", stdout=subprocess.DEVNULL)
            worker.wait(timeout=45)
        except (subprocess.SubprocessError, OSError):
            worker.terminate()
            worker.wait(timeout=15)
    if worker.returncode not in {0, None}:
        raise RuntimeError(f"Spark runner exited with code {worker.returncode}. See {log}.")


def fixtures(config, engine, seed, run_id, wait):
    _, _, topics = load_config()
    publisher = Publisher(config)
    now = utc_now()
    values = []
    for record in simulate(4, seed, "normal", topics):
        values.append(normalize("simulator", record, topics))
    first, later, late, future = (
        value.model_copy(update={"published_at": now + timedelta(seconds=seconds)})
        for value, seconds in zip(values, (-180, -5, -2700, 3600), strict=True)
    )
    for index, event in enumerate((first, later, late, future)):
        stage = f"{run_id}-window-{index}"
        payload = encode(envelope(event, stage))
        publisher.send("raw", [(event.event_id, payload)])
        completion(engine, stage, 1, wait)
        # Give the windows time to observe the new Kafka offsets between stages.
        time.sleep(8)
    return first.event_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--running-services",
        action="store_true",
        help="Use an existing Kafka and PostgreSQL, and launch local Spark",
    )
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    parser.add_argument("--wait", type=float, default=180)
    args = parser.parse_args()
    token = uuid4()
    prefix = f"demo-{token.hex[:12]}"
    os.environ["LIVELENS_STREAM_PREFIX"] = prefix
    os.environ["LIVELENS_STREAM_ROOT"] = f"data/streaming/{prefix}"
    os.environ["LIVELENS_DATA_DIR"] = f"data/streaming/{prefix}/archive"
    if not args.running_services:
        if not shutil.which("docker"):
            raise RuntimeError(
                "Install Docker Desktop or use --running-services with Kafka and PostgreSQL"
            )
        command("docker", "compose", "--profile", "core", "up", "-d", "--wait", "kafka", "postgres")
        command("docker", "compose", "--profile", "streaming", "build", "spark")
    config = settings()
    lens("kafka", "init")
    lens("database", "migrate")
    lens("doctor", "--phase2")
    engine = database.create_engine(database_url())
    worker, log = start(config, args.running_services, "first-spark.log")
    try:
        seed = token.int % (2**62)
        lens(
            "simulate",
            "--sink",
            "kafka",
            "--count",
            "100",
            "--seed",
            str(seed),
            "--scenario",
            "malformed",
            "--run-id",
            prefix,
        )
        completion(engine, prefix, 100, args.wait)
        first = reconcile(engine, Silver(config), prefix, 100)
        assert first["ok"] and first["outcomes"] == {"accepted": 70, "rejected": 30}
        lineage_id = fixtures(config, engine, seed + 1, prefix, args.wait)
        # A distinct physical broker offset with the same logical ID must be deduplicated.
        with database.read(engine) as conn:
            body = conn.execute(
                sa.select(database.events.c.body).where(database.events.c.event_id == lineage_id)
            ).scalar_one()
        duplicate = prefix + "-duplicate"
        Publisher(config).send(
            "raw",
            [
                (
                    lineage_id,
                    encode(
                        {
                            "event": body["event"],
                            "run_id": duplicate,
                            "correlation_id": lineage_id,
                            "produced_at": utc_now().isoformat(),
                        }
                    ),
                )
            ],
        )
        completion(engine, duplicate, 1, args.wait)
        assert reconcile(engine, Silver(config), duplicate, 1)["outcomes"] == {"duplicate": 1}
        lens("lineage", lineage_id)
    finally:
        stop(worker, log)
    restarted, log = start(
        config, args.running_services, "restart-spark.log", "--once", "--no-windows"
    )
    restarted.wait(timeout=args.wait)
    stop(restarted, log)
    assert reconcile(engine, Silver(config), prefix, 100)["outcomes"] == first["outcomes"]
    replay_id = prefix + "-replay"
    lens(
        "replay",
        str(Path(os.environ["LIVELENS_DATA_DIR"]) / "bronze"),
        "--to-kafka",
        "--limit",
        "20",
        "--run-id",
        replay_id,
    )
    replay_worker, replay_log = start(
        config,
        args.running_services,
        "replay-spark.log",
        "--once",
        "--replay",
        "--no-windows",
    )
    replay_worker.wait(timeout=args.wait)
    stop(replay_worker, replay_log)
    replay = reconcile(engine, Silver(config), replay_id, 20)
    assert replay["ok"] and replay["outcomes"] == {"duplicate": 20}
    lens("database", "sql", "--limit", "2", stdout=subprocess.DEVNULL)
    window_ids = [
        config.checkpoint(name).with_suffix(".identity").read_text().strip()
        for name in ("minute", "five", "sliding")
    ]
    with database.read(engine) as conn:
        windows = conn.execute(
            sa.select(database.windows.c.window_kind, sa.func.count())
            .where(database.windows.c.stream_id.in_(window_ids))
            .group_by(database.windows.c.window_kind)
        ).all()
    status = config.root / "metrics" / config.prefix
    progress = {
        file.stem: json.loads(file.read_text(encoding="utf-8"))
        for file in status.glob("*.json")
        if file.name.startswith(("progress-", "watermark-drops-"))
    }
    result = {
        "prefix": prefix,
        "archive_run": first,
        "historical_replay": replay,
        "window_rows": dict(windows),
        "progress": progress,
        "lineage_example": lineage_id,
    }
    output = args.output or config.root / "demo.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    engine.dispose()
    print(f"Demo verification written to {output}")


if __name__ == "__main__":
    main()
