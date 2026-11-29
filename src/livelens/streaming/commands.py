"""CLI wiring for Phase 2. Optional runtime imports stay behind subcommands."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

TOPIC_CHOICES = ("raw", "validated", "dlq", "metrics", "replay")


def register(commands, replay, bench):
    kafka = commands.add_parser("kafka", help="Manage and inspect Kafka")
    actions = kafka.add_subparsers(dest="action", required=True)
    actions.add_parser("init", help="Create namespaced topics")
    actions.add_parser("topics", help="Describe existing namespaced topics")
    for name in ("inspect", "lag"):
        child = actions.add_parser(name)
        child.add_argument("--topic", choices=TOPIC_CHOICES, default="raw")
        child.add_argument("--group", default="livelens-diagnostic")
        if name == "inspect":
            child.add_argument("--limit", type=int, default=10)
            child.add_argument("--seconds", type=float, default=10)
            child.add_argument("--offset", choices=["earliest", "latest"], default="earliest")
            child.add_argument("--commit", action="store_true")
    stream = commands.add_parser("stream", help="Run and inspect Spark streaming")
    actions = stream.add_subparsers(dest="action", required=True)
    start = actions.add_parser("start")
    start.add_argument("--once", action="store_true", help="Drain currently available offsets")
    start.add_argument("--no-windows", action="store_true")
    start.add_argument("--replay", action="store_true", help="Read isolated replay topic")
    start.add_argument("--offline", type=Path, help="Read JSON message fixtures into SQLite")
    actions.add_parser("status")
    actions.add_parser("stop")
    db = commands.add_parser("database", help="Migrate and query the analytics warehouse")
    actions = db.add_subparsers(dest="action", required=True)
    actions.add_parser("migrate")
    actions.add_parser("stats")
    sql = actions.add_parser("sql", help="Execute the curated SQL catalogue")
    sql.add_argument("--query", type=int, help="Run one numbered query")
    sql.add_argument("--limit", type=int, default=10)
    dlq = commands.add_parser("dlq", help="Inspect and replay invalid records")
    actions = dlq.add_subparsers(dest="action", required=True)
    inspect = actions.add_parser("inspect")
    inspect.add_argument("--limit", type=int, default=10)
    retry = actions.add_parser("replay")
    retry.add_argument("failure_id")
    retry.add_argument("corrected", type=Path)
    retry.add_argument("--run-id", default=None)
    reconciliation = commands.add_parser("reconcile", help="Compare warehouse and Silver for a run")
    reconciliation.add_argument("run_id")
    reconciliation.add_argument("--expected", type=int)
    reconciliation.add_argument("--offline", action="store_true")
    lineage = commands.add_parser("lineage", help="Look up a stored event and message coordinates")
    lineage.add_argument("event_id")
    lineage.add_argument("--offline", action="store_true")
    replay.add_argument("--to-kafka", action="store_true")
    replay.add_argument("--kafka-from", choices=["raw", "validated", "replay"])
    replay.add_argument("--destination", choices=["replay", "raw"], default="replay")
    replay.add_argument("--allow-live", action="store_true")
    replay.add_argument("--from-date", help="Inclusive UTC ingestion date")
    replay.add_argument("--to-date", help="Inclusive UTC ingestion date")
    replay.add_argument("--topic-filter")
    replay.add_argument("--limit", type=int, default=1000)
    replay.add_argument("--rate", type=float, default=0)
    replay.add_argument("--run-id", default=None)
    bench.add_argument("mode", nargs="?", choices=["local", "streaming"], default="local")
    bench.add_argument("--rates", type=float, nargs="+", default=[0], help="Streaming send rates")
    bench.add_argument("--wait", type=float, default=120, help="Seconds to wait for each workload")


def selected(args) -> bool:
    return (
        args.command in {"kafka", "stream", "database", "dlq", "reconcile", "lineage"}
        or args.command == "doctor"
        and args.phase2
        or args.command == "replay"
        and args.to_kafka
        or args.command == "benchmark"
        and args.mode == "streaming"
    )


def run_identifier(value):
    value = value or uuid4().hex
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", value):
        raise ValueError("Use 1–128 letters, digits, dots, underscores or dashes for a run ID")
    return value


def status_file(config, name):
    return config.root / "metrics" / config.prefix / f"{name}.json"


def lifecycle(config, action):
    from livelens.storage import LocalSink

    if action == "status":
        path = status_file(config, "runner").parent
        return {
            item.stem: json.loads(item.read_text(encoding="utf-8"))
            for item in sorted(path.glob("*.json"))
            if item.stem != "stop"
        }
    active = status_file(config, "runner")
    if not active.is_file():
        raise ValueError("No stream runner has registered in this state directory")
    info = json.loads(active.read_text(encoding="utf-8"))
    if info["status"] != "running":
        raise ValueError("The stream runner reports that it is stopped")
    LocalSink(config.root).write(
        f"metrics/{config.prefix}/stop.json", json.dumps({"token": info["token"]}).encode()
    )
    return {"stop_requested": True, "token": info["token"]}


def kafka_command(config, args, report):
    from livelens.streaming import kafka

    if args.action == "init":
        report(kafka.ensure_topics(config))
    elif args.action == "topics":
        report(kafka.describe_topics(config))
    elif args.action == "lag":
        report(kafka.lag(config, args.topic, args.group))
    else:
        if not 1 <= args.limit <= 10000 or not 0 < args.seconds <= 600:
            raise ValueError("Use a positive bounded inspection limit and timeout")
        consumer = kafka.diagnostic(config, args.group, args.offset)
        try:
            target = config.topic(args.topic)
            for message in kafka.messages(consumer, target, args.limit, args.seconds):
                value = message.value() or b""
                try:
                    row = json.loads(value)
                    # Utilities show lineage fields without leaving live content in terminal logs.
                    summary = {
                        key: row[key]
                        for key in (
                            "run_id",
                            "event_id",
                            "failure_id",
                            "category",
                            "accepted_count",
                            "rejected_count",
                            "duplicate_count",
                        )
                        if isinstance(row, dict) and key in row
                    }
                except ValueError:
                    summary = {"invalid_json": True}
                report(
                    {
                        "topic": target,
                        "partition": message.partition(),
                        "offset": message.offset(),
                        "assignment": [item.partition for item in consumer.assignment()],
                        "key": (message.key() or b"").decode(errors="replace")[:128],
                        "summary": summary,
                    }
                )
                sys.stdout.flush()
                if args.commit:
                    consumer.commit(message=message, asynchronous=False)
        finally:
            consumer.close()
    return 0


def doctor(config, report):
    from importlib.metadata import version

    import sqlalchemy as sa

    from livelens.streaming import database, kafka
    from livelens.streaming.config import database_url

    health = {
        "python": sys.version.split()[0],
        "packages": {
            name: version(name)
            for name in (
                "pyspark",
                "confluent-kafka",
                "sqlalchemy",
                "psycopg",
                "alembic",
                "pyarrow",
            )
        },
        "docker_on_path": shutil.which("docker") is not None,
        "java": "missing",
        "kafka": "unavailable",
        "postgresql": "unavailable",
    }
    if java := shutil.which("java"):
        process = subprocess.run(
            [java, "-version"], check=False, capture_output=True, text=True, timeout=10
        )
        health["java"] = (process.stderr or process.stdout).splitlines()[0]
    try:
        from confluent_kafka import KafkaException
    except ImportError:
        health["kafka"] = "Kafka client unavailable in this Python runtime"
    else:
        try:
            health["kafka"] = kafka.describe_topics(config)
        except KafkaException as exc:
            health["kafka"] = type(exc).__name__
    try:
        engine = database.create_engine(database_url())
        try:
            with database.read(engine) as conn:
                health["postgresql"] = conn.execute(sa.text("SELECT version()")).scalar()
        finally:
            engine.dispose()
    except (ValueError, sa.exc.SQLAlchemyError) as exc:
        health["postgresql"] = type(exc).__name__
    report(health)
    return int(not isinstance(health["kafka"], list) or "PostgreSQL" not in health["postgresql"])


def warehouse_command(config, engine, args, report):
    import sqlalchemy as sa

    from livelens.streaming import database
    from livelens.streaming.silver import Silver, reconcile

    if args.command == "stream":
        from livelens.streaming.spark import run

        if args.offline:
            database.migrate(engine)
        run(config, engine, args.offline, args.once, not args.no_windows, args.replay)
        return 0
    if args.command == "reconcile":
        result = reconcile(engine, Silver(config), args.run_id, args.expected)
        report(result)
        return 0 if result["ok"] else 1
    if args.command == "database" and args.action == "migrate":
        database.migrate(engine)
        report({"migration": "head"})
        return 0
    with database.read(engine) as conn:
        if args.command == "lineage":
            events, receipts = database.events, database.receipts
            event = (
                conn.execute(
                    sa.select(events.c.body, events.c.batch_key).where(
                        events.c.event_id == args.event_id
                    )
                )
                .mappings()
                .one_or_none()
            )
            rows = (
                conn.execute(
                    sa.select(receipts).where(receipts.c.event_id == args.event_id).limit(100)
                )
                .mappings()
                .all()
            )
            redacted = (
                None
                if event is None
                else {
                    k: event["body"][k]
                    for k in (
                        "event_id",
                        "source",
                        "source_record_id",
                        "run_id",
                        "kafka_topic",
                        "kafka_partition",
                        "kafka_offset",
                        "processing_run_id",
                        "event_time",
                    )
                }
                | {
                    "batch_key": event["batch_key"],
                    "silver_partition": f"date={event['body']['event_time'][:10]}/source={event['body']['source']}",
                }
            )
            report({"event": redacted, "receipts": [dict(row) for row in rows]})
            return 0 if event else 1
        if args.command == "dlq":
            errors = database.errors
            if args.action == "inspect":
                if not 0 <= args.limit <= 1000:
                    raise ValueError("Use a DLQ sample limit from 0 to 1,000")
                counts = conn.execute(
                    sa.select(errors.c.category, sa.func.count()).group_by(errors.c.category)
                ).all()
                rows = conn.execute(sa.select(errors.c.body).limit(args.limit)).scalars().all()
                report(
                    {
                        "counts": dict(counts),
                        "sample": [
                            {k: v for k, v in row.items() if k != "original_payload"}
                            for row in rows
                        ],
                    }
                )
                return 0
            from livelens.streaming.replay import corrected

            failure = conn.execute(
                sa.select(errors.c.body).where(errors.c.failure_id == args.failure_id)
            ).scalar_one_or_none()
            if failure is None:
                raise ValueError("Failure ID was not found")
            report(corrected(config, failure, args.corrected, run_identifier(args.run_id)))
            return 0
        if args.action == "stats":
            tables = (
                database.events,
                database.bridge,
                database.windows,
                database.receipts,
                database.errors,
                database.runs,
            )
            report(
                {
                    table.name: conn.execute(sa.select(sa.func.count()).select_from(table)).scalar()
                    for table in tables
                }
            )
        else:
            catalog = Path("sql/analytics/queries.sql").read_text(encoding="utf-8")
            definitions = re.split(r"^-- (\d+)\. (.+)\n", catalog, flags=re.MULTILINE)[1:]
            if args.query is not None and str(args.query).zfill(2) not in definitions[::3]:
                raise ValueError("That SQL catalogue number does not exist")
            if not 0 <= args.limit <= 1000:
                raise ValueError("Use a SQL sample limit from 0 to 1,000")
            report(
                [
                    {
                        "id": int(position),
                        "title": title,
                        "rows": [
                            dict(row)
                            for row in conn.execute(sa.text(query.strip()))
                            .mappings()
                            .fetchmany(args.limit)
                        ],
                    }
                    for position, title, query in zip(
                        definitions[::3], definitions[1::3], definitions[2::3], strict=True
                    )
                    if args.query in (None, int(position))
                ]
            )
    return 0


def run_command(args, report):
    from sqlalchemy import URL

    from livelens.streaming import database
    from livelens.streaming.config import database_url, settings

    config = settings()
    command = args.command
    if command == "doctor":
        return doctor(config, report)
    if command == "kafka":
        return kafka_command(config, args, report)
    if command == "stream" and args.action in {"status", "stop"}:
        report(lifecycle(config, args.action))
        return 0
    if command == "replay":
        from livelens.streaming.replay import replay

        args.run_id = run_identifier(args.run_id)
        report(replay(config, args))
        return 0
    offline = getattr(args, "offline", None)
    if offline:
        config.root.mkdir(parents=True, exist_ok=True)
    url = (
        URL.create("sqlite", database=str(config.root / "offline.sqlite"))
        if offline
        else database_url()
    )
    engine = database.create_engine(url)
    try:
        if command == "benchmark":
            from livelens.streaming.benchmark import run

            report(run(config, engine, args))
            return 0
        return warehouse_command(config, engine, args, report)
    finally:
        engine.dispose()
