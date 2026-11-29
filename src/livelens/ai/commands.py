"""Phase 3 command registration with lazy research dependencies."""

import json
from pathlib import Path


def register(commands):
    ai = commands.add_parser("ai", help="Train, serve and run Phase 3 intelligence")
    sub = ai.add_subparsers(dest="ai_action", required=True)
    for key in ("doctor", "models", "registry", "schema"):
        command = sub.add_parser(key)
        if key == "schema":
            command.add_argument("output", type=Path)
    fetch = sub.add_parser("download")
    fetch.add_argument(
        "models",
        nargs="+",
        choices=["sentiment", "embedding", "emotion", "ner", "tiny", "multilingual"],
    )
    train = sub.add_parser("train")
    train.add_argument("task", choices=["sentiment", "tiny"])
    train.add_argument("--download", action="store_true")
    train.add_argument("--train-size", type=int)
    train.add_argument("--test-size", type=int)
    train.add_argument("--epochs", type=int)
    train.add_argument("--output", type=Path)
    optimize = sub.add_parser("optimize")
    optimize.add_argument("--output", type=Path, default=Path("reports/phase3/onnx.json"))
    compare = sub.add_parser("evaluate")
    compare.add_argument("task", choices=["sentiment"])
    compare.add_argument("--output", type=Path, default=Path("reports/phase3/sentiment.json"))
    predict = sub.add_parser("predict")
    predict.add_argument("--text", required=True)
    predict.add_argument("--profile", choices=["lightweight", "balanced", "advanced", "research"])
    for label in ("enrich", "embeddings"):
        command = sub.add_parser(label)
        if label == "embeddings":
            command.add_argument("action", choices=["build"])
        command.add_argument("--path", type=Path, required=True)
        command.add_argument("--limit", type=int, default=1000)
        command.add_argument("--postgres", action="store_true")
    migrate = sub.add_parser("migrate")
    migrate.add_argument("--vector", action="store_true")
    stream = sub.add_parser("stream")
    stream.add_argument("action", choices=["init", "start", "status"])
    stream.add_argument("--group", default="livelens-ai-v1")
    stream.add_argument("--limit", type=int, default=0)
    stream.add_argument("--seconds", type=float, default=0)
    search = sub.add_parser("search")
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--source")
    search.add_argument("--topic")
    search.add_argument("--since")
    search.add_argument("--until")
    search.add_argument("--postgres", action="store_true")
    similarity = sub.add_parser("similarity")
    similarity.add_argument("--threshold", type=float, default=0.85)
    similarity.add_argument("--postgres", action="store_true")
    topics = sub.add_parser("topics")
    topics.add_argument("action", choices=["discover"])
    topics.add_argument("--groups", type=int, default=3)
    topics.add_argument("--postgres", action="store_true")
    anomalies = sub.add_parser("anomalies")
    anomalies.add_argument("action", choices=["detect"])
    forecast = sub.add_parser("forecast")
    forecast.add_argument("--horizon", type=int, default=5)
    for command in (anomalies, forecast):
        command.add_argument("--series", type=Path, help="JSON array of nonnegative observations")
    drift = sub.add_parser("drift")
    drift.add_argument("action", choices=["report"])
    for command in (anomalies, forecast, drift):
        command.add_argument("--postgres", action="store_true")
    drift.add_argument("--reference", type=Path, required=True)
    drift.add_argument("--current", type=Path, required=True)
    feedback = sub.add_parser("feedback")
    feedback.add_argument("action", choices=["list", "add"])
    feedback.add_argument("--prediction-id")
    feedback.add_argument("--label")
    feedback.add_argument("--note", default="")
    feedback.add_argument("--postgres", action="store_true")
    benchmark = sub.add_parser("benchmark")
    benchmark.add_argument("--sizes", nargs="+", type=int, default=[100, 1000, 10000])
    benchmark.add_argument("--output", type=Path, default=Path("reports/phase3/benchmark.json"))
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8010)
    promote = sub.add_parser("promote")
    promote.add_argument("version")
    promote.add_argument("--rollback", action="store_true")


def run(args, report):
    import sys

    from livelens.ai.config import settings
    from livelens.ai.models import catalogue, classical, download, model_path

    config = settings()
    action = args.ai_action
    if getattr(args, "profile", None):
        config = config.model_copy(update={"profile": args.profile})
    models = catalogue()
    if action in {"doctor", "models"}:
        from importlib.metadata import PackageNotFoundError, version

        installed = {}
        for package in (
            "scikit-learn",
            "mlflow",
            "torch",
            "transformers",
            "sentence-transformers",
            "fastapi",
        ):
            try:
                installed[package] = version(package)
            except PackageNotFoundError:
                installed[package] = None
        report(
            {
                "profile": config.profile,
                "python": sys.version.split()[0],
                "packages": installed,
                "classical_ready": (config.root / "models/champion").is_file(),
                "models": {
                    key: {**value, "cached": (model_path(config, key) / value["weight"]).is_file()}
                    for key, value in models.items()
                    if isinstance(value, dict)
                },
            }
        )
        return 0
    if action == "download":
        report({key: str(download(config, key)) for key in args.models})
        return 0
    if action == "registry":
        report(
            [
                json.loads(path.read_text(encoding="utf-8"))
                for path in sorted((config.root / "models").glob("*.json"))
            ]
        )
        return 0
    if action == "promote":
        _, candidate = classical(config, args.version)
        _, current = classical(config)
        if (
            not args.rollback
            and current
            and (
                candidate["fingerprint"] != current["fingerprint"]
                or candidate["metrics"]["cv_macro_f1"] < current["metrics"]["cv_macro_f1"]
            )
        ):
            raise ValueError("Candidate does not meet matching-dataset cross-validation criteria")
        from livelens.storage import LocalSink

        LocalSink(config.root).write("models/champion", args.version.encode("ascii"))
        report({"champion": args.version})
        return 0
    if action == "train":
        from livelens.ai.config import load_yaml

        policy = load_yaml("training")
        if args.train_size is None:
            args.train_size = policy[
                "tiny_train_size" if args.task == "tiny" else "classical_train_size"
            ]
        args.test_size = policy["held_out_size"] if args.test_size is None else args.test_size
        args.epochs = policy["tiny_epochs"] if args.epochs is None else args.epochs
        if (
            not 30 <= args.train_size <= 45000
            or not 30 <= args.test_size <= 13000
            or not 1 <= args.epochs <= 10
        ):
            raise ValueError("Training size, test size or epoch count exceeds safe bounds")
        if args.task == "tiny":
            from livelens.ai.experiments import fine_tune

            value = fine_tune(
                config,
                args.output or Path("reports/phase3/fine-tune.json"),
                args.train_size,
                args.epochs,
                policy["seed"],
            )
        else:
            from livelens.ai.training import dataset, train

            splits, manifest = dataset(config.root, models["tweeteval"], args.download)
            value = train(
                config,
                splits,
                manifest,
                args.output or Path("reports/phase3/sentiment.json"),
                args.train_size,
                args.test_size,
                policy["seed"],
            )
        report(value)
        return 0
    if action == "optimize":
        from livelens.ai.optimization import optimize

        report(optimize(config, args.output))
        return 0
    if action == "evaluate":
        from livelens.ai.experiments import compare

        report(compare(config, args.output))
        return 0
    if action == "predict":
        from livelens.ai.api import preview
        from livelens.ai.inference import Intelligence

        report(
            [row.model_dump(mode="json") for row in Intelligence(config).infer(preview(args.text))]
        )
        return 0
    if action == "schema":
        from livelens.ai.inference import Prediction

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(Prediction.model_json_schema(), indent=2) + "\n", encoding="utf-8"
        )
        return 0
    if action == "serve":
        import uvicorn

        uvicorn.run("livelens.ai.api:create_app", factory=True, host="127.0.0.1", port=args.port)
        return 0
    if action in {"forecast", "anomalies", "drift"}:
        from livelens.ai import analytics
        from livelens.ai.training import log_result

        if action == "drift":
            result = analytics.drift(
                *[json.loads(p.read_text(encoding="utf-8")) for p in (args.reference, args.current)]
            )
            config.root.mkdir(parents=True, exist_ok=True)
            (config.root / "latest-drift.json").write_text(
                json.dumps(result, indent=2), encoding="utf-8"
            )
        else:
            source = (
                json.loads(args.series.read_text(encoding="utf-8"))
                if args.series
                else analytics.fixture_series()
            )
            result = (
                analytics.forecast(source, args.horizon)
                if action == "forecast"
                else {"alerts": analytics.anomalies(source)}
            )
            result = {"population": "input-file" if args.series else "synthetic fixture", **result}
        result["run_id"] = log_result(config, action, {"mode": action}, result)
        from livelens.ai.store import Warehouse
        from livelens.streaming.config import database_url

        store = Warehouse(config.root, database_url() if args.postgres else None)
        try:
            store.migrate()
            result["analysis_id"] = store.record_analysis(action, result)
        finally:
            store.engine.dispose()
        report(result)
        return 0
    return stored(config, action, args, report)


def stored(config, action, args, report):
    from livelens.ai import analytics, pipeline
    from livelens.ai.models import Pretrained, catalogue
    from livelens.ai.store import Warehouse
    from livelens.ai.text import clean
    from livelens.streaming.config import database_url
    from livelens.streaming.config import settings as stream_settings

    if action == "stream":
        kafka = stream_settings()
        if args.action == "init":
            report(pipeline.init_topics(kafka))
            return 0
        if args.action == "status":
            path = config.root / "stream" / f"{kafka.prefix}.json"
            report(
                json.loads(path.read_text(encoding="utf-8"))
                if path.is_file()
                else {"state": "unknown"}
            )
            return 0
    remote = action in {"stream", "migrate"} or getattr(args, "postgres", False)
    store = Warehouse(config.root, database_url() if remote else None)
    try:
        vectors = action == "migrate" and args.vector
        store.migrate(vectors)
        if action == "migrate":
            result = {"migrated": True, "pgvector": vectors}
        elif action == "stream":
            if args.limit < 0 or args.seconds < 0:
                raise ValueError("Stream limit and duration must be nonnegative")
            result = pipeline.stream(config, kafka, store, args.group, args.limit, args.seconds)
        elif action in {"enrich", "embeddings"}:
            if not 1 <= args.limit <= 100000:
                raise ValueError("Enrichment limit must be from 1 to 100,000")
            if action == "embeddings" and config.profile == "lightweight":
                config = config.model_copy(update={"profile": "balanced"})
            result = pipeline.enrich(config, store, pipeline.events_from(args.path, args.limit))
        elif action == "search":
            vector = Pretrained(config).embeddings([clean(args.query)])[0]
            result = store.search(
                vector,
                catalogue()["embedding"]["revision"],
                args.limit,
                args.source,
                args.topic,
                args.since,
                args.until,
            )
        elif action == "similarity":
            result = analytics.similar_events(store.list("embedding", 400), args.threshold)
            result["analysis_id"] = store.record_analysis("similarity", result)
        elif action == "topics":
            result = analytics.discover(store.list("embedding"), args.groups)
        elif action == "feedback":
            if args.action == "add":
                if (
                    not args.prediction_id
                    or not args.label
                    or len(args.label) > 120
                    or len(args.note) > 500
                ):
                    raise ValueError("Provide prediction ID and correction within the field limits")
                result = {"id": store.feedback(args.prediction_id, args.label, clean(args.note))}
            else:
                result = sorted(
                    (row for row in store.list("sentiment") if row["status"] == "review"),
                    key=lambda row: row["calibrated_confidence"] or row["confidence"] or 0,
                )
        elif action == "benchmark":
            if any(not 1 <= amount <= 10000 for amount in args.sizes):
                raise ValueError("Benchmark sizes must be from 1 to 10,000")
            from tempfile import TemporaryDirectory

            with TemporaryDirectory(dir=config.root, ignore_cleanup_errors=True) as folder:
                isolated = Warehouse(Path(folder))
                try:
                    isolated.migrate()
                    result = pipeline.benchmark(config, isolated, args.sizes, args.output)
                finally:
                    isolated.engine.dispose()
        report(result)
        return 0
    finally:
        store.engine.dispose()
