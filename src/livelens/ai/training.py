"""Train, calibrate and evaluate on disjoint, versioned TweetEval splits."""

import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
import requests
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, log_loss
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from livelens.ai.text import clean, vader_label
from livelens.schema import utc_now

LABELS = ["negative", "neutral", "positive"]
SPLITS = ("test", "val", "train")


def dataset(root: Path, revision: str, download: bool) -> tuple[dict, dict]:
    folder = root / "datasets" / revision
    folder.mkdir(parents=True, exist_ok=True)
    seen = set()
    output = {}
    fingerprints = {}
    dropped = {}
    for split in SPLITS:
        inputs = []
        for kind in ("text", "labels"):
            filename = f"{split}_{kind}.txt"
            file = folder / filename
            if not file.exists():
                if not download:
                    raise ValueError("TweetEval cache is missing. Use --download explicitly.")
                url = f"https://raw.githubusercontent.com/cardiffnlp/tweeteval/{revision}/datasets/sentiment/{filename}"
                response = requests.get(url, timeout=(10, 40))
                response.raise_for_status()
                temp = file.with_suffix(".tmp")
                temp.write_bytes(response.content)
                temp.replace(file)
            raw = file.read_bytes()
            fingerprints[filename] = hashlib.sha256(raw).hexdigest()
            inputs.append(raw.decode("utf-8").splitlines())
        rows = []
        rejected = 0
        for text, label in zip(*inputs, strict=True):
            normalized = clean(text, "twitter")
            key = normalized.casefold()
            if not key or key in seen or label not in {"0", "1", "2"}:
                rejected += 1
                continue
            seen.add(key)
            rows.append((normalized, int(label)))
        output[split] = rows
        dropped[split] = rejected
    manifest = {
        "dataset": "TweetEval sentiment",
        "task": "three-class English social-text sentiment",
        "revision": revision,
        "downloaded_at_utc": utc_now().isoformat() if download else None,
        "source": "https://github.com/cardiffnlp/tweeteval",
        "license": "Benchmark repository MIT; underlying posts retain original rights",
        "labels": LABELS,
        "sha256": fingerprints,
        "removed": dropped,
        "limitations": "English Twitter domain, historical posts, deduplication preserves test before validation and train",
        "class_counts": {
            key: dict(Counter(LABELS[y] for _, y in val)) for key, val in output.items()
        },
    }
    return output, manifest


def subset(rows, size, seed):
    if size is None or len(rows) <= size:
        return rows
    indexes, _ = train_test_split(
        np.arange(len(rows)), train_size=size, random_state=seed, stratify=[y for _, y in rows]
    )
    return [rows[index] for index in indexes]


def calibrated(p, temperature):
    return softmax(np.log(np.clip(p, 1e-12, 1)) / temperature, axis=1)


def calibration(p, y):
    values = np.asarray(y)
    best = p.max(axis=1)
    correct = p.argmax(axis=1) == values
    bins = []
    for start in np.linspace(0, 0.9, 10):
        selected = (best >= start) & (best < start + 0.1 if start < 0.89 else best <= 1)
        if selected.any():
            bins.append(
                {
                    "count": int(selected.sum()),
                    "confidence": float(best[selected].mean()),
                    "accuracy": float(correct[selected].mean()),
                }
            )
    return {
        "bins": bins,
        "ece": sum(b["count"] * abs(b["confidence"] - b["accuracy"]) for b in bins) / len(values),
        "brier_multiclass": float(np.square(p - np.eye(3)[values]).sum(axis=1).mean()),
    }


def metrics(y, labels, elapsed, p=None):
    report = classification_report(
        y, labels, labels=[0, 1, 2], target_names=LABELS, output_dict=True, zero_division=0
    )
    return {
        "accuracy": accuracy_score(y, labels),
        "macro_f1": report["macro avg"]["f1-score"],
        "weighted_f1": report["weighted avg"]["f1-score"],
        "classes": report,
        "confusion": confusion_matrix(y, labels, labels=[0, 1, 2]).tolist(),
        "seconds": elapsed,
        "texts_per_second": len(y) / max(elapsed, 1e-9),
        "reliability": calibration(p, y) if p is not None else None,
    }


def tracking(root):
    import mlflow

    root.mkdir(parents=True, exist_ok=True)
    uri = os.getenv(
        "LIVELENS_MLFLOW_URI", "sqlite:///" + (root / "tracking.sqlite").resolve().as_posix()
    )
    mlflow.set_tracking_uri(uri)
    return mlflow


def log_result(config, name, params, result, artifact=None):
    mlflow = tracking(config.root)
    experiment = "livelens-" + name
    client = mlflow.MlflowClient()
    existing = client.get_experiment_by_name(experiment)
    experiment_id = (
        existing.experiment_id
        if existing
        else client.create_experiment(
            experiment,
            artifact_location=(config.root / "mlartifacts" / experiment).resolve().as_uri(),
        )
    )
    with mlflow.start_run(experiment_id=experiment_id) as run:
        mlflow.log_params(params)
        for key, value in result.items():
            if isinstance(value, (float, int)):
                mlflow.log_metric(key, value)
        mlflow.log_dict(result, "evaluation.json")
        if artifact:
            mlflow.log_artifact(str(artifact))
        return run.info.run_id


def train(config, splits, manifest, output, maximum, testing, seed):
    from skops.io import dump
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    tr_x, tr_y = zip(*subset(splits["train"], maximum, seed), strict=True)
    va_x, va_y = zip(*subset(splits["val"], 1500, seed), strict=True)
    te_x, te_y = zip(*subset(splits["test"], testing, seed), strict=True)
    rows = {}
    algo = SentimentIntensityAnalyzer()
    start = perf_counter()
    baseline = [
        LABELS.index(vader_label(algo.polarity_scores(clean(t, "vader"))["compound"])) for t in te_x
    ]
    rows["vader"] = metrics(te_y, baseline, perf_counter() - start)
    fingerprint = hashlib.sha256(
        json.dumps(manifest["sha256"], sort_keys=True).encode()
    ).hexdigest()
    rows["vader"]["run_id"] = log_result(
        config,
        "sentiment",
        {"model": "vader", "seed": seed, "fingerprint": fingerprint},
        rows["vader"],
    )
    folder = config.root / "models"
    folder.mkdir(parents=True, exist_ok=True)
    for name, classifier, search in (
        ("logistic", LogisticRegression(max_iter=300, class_weight="balanced"), [0.5, 2.0]),
        ("naive-bayes", MultinomialNB(), [0.2, 1.0]),
    ):
        field = "model__C" if name == "logistic" else "model__alpha"
        pipeline = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, 2), max_features=35000, min_df=2, sublinear_tf=True
                    ),
                ),
                ("model", classifier),
            ]
        )
        selection = GridSearchCV(
            pipeline,
            {field: search},
            scoring="f1_macro",
            n_jobs=1,
            cv=StratifiedKFold(3, shuffle=True, random_state=seed),
        )
        selection.fit(tr_x, tr_y)
        model = selection.best_estimator_
        raw_validation = model.predict_proba(va_x)
        temperature = float(
            minimize_scalar(
                lambda t, baseline=raw_validation: log_loss(
                    va_y, calibrated(baseline, t), labels=[0, 1, 2]
                ),
                bounds=(0.25, 5),
                method="bounded",
            ).x
        )
        start = perf_counter()
        raw = model.predict_proba(te_x)
        p = calibrated(raw, temperature)
        value = metrics(te_y, p.argmax(axis=1), perf_counter() - start, p)
        value["raw_reliability"] = calibration(raw, te_y)
        value["temperature"] = temperature
        value["cv_macro_f1"] = selection.best_score_
        contents = {
            "training": len(tr_y),
            "test": len(te_y),
            "validation": len(va_y),
            "seed": seed,
            "fingerprint": fingerprint,
            **selection.best_params_,
        }
        artifact = folder / f"{name}-{fingerprint[:12]}-{seed}-{len(tr_y)}.skops"
        dump(model, artifact)
        version = hashlib.sha256(artifact.read_bytes()).hexdigest()
        versioned = folder / f"{name}-{version}.skops"
        artifact.replace(versioned)
        value["artifact_bytes"] = versioned.stat().st_size
        value["model_version"] = version
        value["run_id"] = log_result(
            config, "sentiment", {"model": name, **contents}, value, versioned
        )
        (folder / f"{name}-{version}.json").write_text(
            json.dumps(
                {
                    "name": name,
                    "version": version,
                    "temperature": temperature,
                    "artifact": versioned.name,
                    "metrics": value,
                    **contents,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        pointer = folder / "champion"
        if name == "logistic" and not pointer.exists():
            pointer.write_text(version, encoding="ascii")
        rows[name] = value
    result = {
        "dataset": manifest,
        "seed": seed,
        "splits": {"train": len(tr_y), "validation": len(va_y), "test": len(te_y)},
        "models": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
