"""Bounded offline clustering, trend statistics and time-series reliability."""

from collections import Counter

import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score


def discover(rows, groups=3):
    valid = [row for row in rows if row["output"].get("vector")]
    count = min(groups, len(valid) - 1)
    if count < 2:
        raise ValueError("At least three embeddings are required")
    revision = valid[0]["revision"]
    valid = [row for row in valid if row["revision"] == revision]
    if len(valid) <= count:
        raise ValueError("Use one model revision with enough embeddings")
    vectors = np.array([row["output"]["vector"] for row in valid])
    fitted = KMeans(n_clusters=count, n_init=10, random_state=42).fit(vectors)
    if len(set(fitted.labels_)) < 2:
        raise ValueError("Embeddings do not form distinct clusters")
    topics = []
    for index, center in enumerate(fitted.cluster_centers_):
        members = np.flatnonzero(fitted.labels_ == index)
        if not len(members):
            continue
        ranks = sorted(members, key=lambda idx: float(np.linalg.norm(vectors[idx] - center)))
        trend = Counter(r["event_time"][:10] for i in members if (r := valid[i]))
        topics.append(
            {
                "cluster": index,
                "size": len(members),
                "daily_counts": dict(trend),
                "events": [valid[i]["event_id"] for i in ranks[:5]],
                "configured_topic_hints": Counter(
                    t for i in members for t in valid[i]["topics"]
                ).most_common(5),
            }
        )
    score = silhouette_score(
        vectors, fitted.labels_, sample_size=min(1000, len(valid)), random_state=42
    )
    return {
        "method": "k-means on normalized embeddings",
        "revision": revision,
        "silhouette": float(score),
        "clusters": topics,
    }


def anomalies(values, fit=48):
    from livelens.ai.config import load_yaml

    threshold = load_yaml("monitoring")["volume_z_threshold"]
    series = np.asarray(values, dtype=float)
    if len(series) <= fit or fit < 12 or not np.isfinite(series).all():
        raise ValueError("Use a finite series with at least 12 reference points and later values")
    reference, observed = series[:fit], series[fit:]
    scale = max(reference.std(), 0.001)
    model = IsolationForest(n_estimators=100, contamination=0.05, random_state=42).fit(
        reference[:, None]
    )
    scores = model.decision_function(observed[:, None])
    result = []
    for index, (value, isolation) in enumerate(zip(observed, scores, strict=True), fit):
        score = (value - reference.mean()) / scale
        if abs(score) >= threshold or isolation < 0:
            result.append(
                {
                    "index": index,
                    "value": float(value),
                    "expected": float(reference.mean()),
                    "z": float(score),
                    "isolation": float(isolation),
                    "rolling_alert": bool(abs(score) >= threshold),
                    "isolation_alert": bool(isolation < 0),
                }
            )
    return result


def similar_events(rows: list[dict], threshold: float = 0.85, limit: int = 50) -> dict:
    if not 0 <= threshold <= 1 or not 1 <= limit <= 1000:
        raise ValueError("Similarity threshold or relationship count is out of range")
    by_revision = {}
    for row in rows[:400]:
        if row["output"].get("vector"):
            by_revision.setdefault(row["revision"], []).append(row)
    matches = []
    for revision, group in by_revision.items():
        vectors = np.array([row["output"]["vector"] for row in group])
        similarity = np.clip(vectors @ vectors.T, -1, 1)
        left, right = np.where(np.triu(similarity >= threshold, k=1))
        for a, b in zip(left, right, strict=True):
            first, second = group[a]["event_id"], group[b]["event_id"]
            if first != second:
                matches.append(
                    {
                        "event_a": first,
                        "event_b": second,
                        "cosine": float(similarity[a, b]),
                        "revision": revision,
                    }
                )
    return {
        "threshold": threshold,
        "examined_vectors": sum(map(len, by_revision.values())),
        "matches": sorted(matches, key=lambda row: -row["cosine"])[:limit],
    }


def forecast(values, horizon=5):
    data = np.asarray(values, dtype=float)
    if len(data) < 24 or not 1 <= horizon <= 168 or not np.isfinite(data).all() or (data < 0).any():
        raise ValueError("Need 24 finite nonnegative observations and a 1–168 step horizon")
    cut = int(0.75 * len(data))

    def smoother(prefix, alpha=0.35):
        level = prefix[0]
        for sample in prefix[1:]:
            level = alpha * sample + (1 - alpha) * level
        return level

    methods = {"last-value": lambda past: past[-1], "exponential-smoothing": smoother}
    results = {}
    for name, method in methods.items():
        errors = np.array([data[i] - method(data[:i]) for i in range(cut, len(data))])
        bound = float(np.quantile(np.abs(errors), 0.9))
        future = float(method(data))
        results[name] = {
            "mae": float(np.abs(errors).mean()),
            "rmse": float(np.sqrt(np.square(errors).mean())),
            "forecast": [future] * horizon,
            "empirical_residual_band": [max(0, future - bound), future + bound],
        }
    return {"train": cut, "rolling_test": len(data) - cut, "methods": results}


def drift(reference, observed):
    from livelens.ai.config import load_yaml

    policy = load_yaml("monitoring")
    minimum = policy["reference_minimum"]
    if min(len(reference), len(observed)) < minimum:
        raise ValueError(f"Drift report requires {minimum} records in each cohort")
    results = {}
    for key in ("source", "language", "label", "status", "model"):
        points = sorted({str(r.get(key)) for r in (*reference, *observed)})
        histograms = [Counter(str(r.get(key)) for r in cohort) for cohort in (reference, observed)]
        distance = (
            sum(
                abs(histograms[0][p] / len(reference) - histograms[1][p] / len(observed))
                for p in points
            )
            / 2
        )
        results[key] = {
            "total_variation": distance,
            "flag": distance >= policy["categorical_total_variation"],
        }
    for key, field in (("confidence", "confidence"), ("duration", "duration_ms")):
        cohorts = [
            [r[field] for r in group if r.get(field) is not None] for group in (reference, observed)
        ]
        if min(map(len, cohorts)) >= 20:
            from scipy.stats import ks_2samp

            result = ks_2samp(*cohorts)
            results[key] = {
                "ks_statistic": float(result.statistic),
                "p_value": float(result.pvalue),
                "flag": bool(
                    result.statistic >= policy["ks_effect_floor"]
                    and result.pvalue < policy["ks_p_value"]
                ),
            }
    return {"reference": len(reference), "current": len(observed), "metrics": results}


def fixture_series():
    rng = np.random.default_rng(42)
    t = np.arange(90)
    values = np.floor(40 + 5 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 2, len(t)))
    values[[60, 74]] += [38, 45]
    return values.tolist()
