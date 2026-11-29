"""Versioned per-task output with explicit uncertainty and incomplete stages."""

from time import perf_counter
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from livelens.ai.models import Pretrained, catalogue, classical
from livelens.ai.text import WORDS, aspects, clean, language, vader_label
from livelens.ai.training import LABELS, calibrated
from livelens.schema import Event, digest, utc_now


class Prediction(BaseModel):
    enrichment_schema_version: Literal["1.0"] = "1.0"
    prediction_id: str = Field(pattern="^[0-9a-f]{64}$")
    event_id: str = Field(pattern="^[0-9a-f]{64}$")
    task: str
    model: str
    version: str
    revision: str
    inferred_at: AwareDatetime
    duration_ms: float = Field(ge=0)
    label: str | None = None
    confidence: float | None = Field(None, ge=0, le=1)
    calibrated_confidence: float | None = Field(None, ge=0, le=1)
    status: Literal["ok", "review", "unavailable", "error"]
    language: str
    source: str
    topics: list[str]
    event_time: AwareDatetime
    is_synthetic: bool
    output: dict


def explain(model, text, target):
    vec = model.named_steps["tfidf"]
    features = vec.transform([text]).tocoo()
    names = vec.get_feature_names_out()
    weights = model.named_steps["model"].coef_[target]
    contributions = [
        (str(names[col]), float(value * weights[col]))
        for col, value in zip(features.col, features.data, strict=True)
    ]
    return [
        {"feature": feature, "contribution": value}
        for feature, value in sorted(contributions, key=lambda pair: -abs(pair[1]))[:8]
    ]


class Intelligence:
    def __init__(self, config):
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

        self.config = config
        self.vader = SentimentIntensityAnalyzer()
        self.model, self.manifest = classical(config)
        self.pretrained = Pretrained(config)

    def infer(self, event: Event) -> list[Prediction]:
        text = clean(
            " ".join(filter(None, (event.title, event.content))), max_chars=self.config.max_chars
        )
        if not text:
            raise ValueError("No usable input after normalization")
        lang, language_score = language(text)
        outputs = []

        def emit(task, name, version, operation):
            started = perf_counter()
            try:
                payload, label, score, probability, state = operation()
            except (ValueError, RuntimeError, ImportError, OSError) as exc:
                payload, label, score, probability = (
                    {"error_category": type(exc).__name__},
                    None,
                    None,
                    None,
                )
                state = (
                    "unavailable"
                    if isinstance(exc, (ValueError, ImportError, OSError))
                    else "error"
                )
            published = event.published_at or event.ingested_at
            outputs.append(
                Prediction(
                    prediction_id=digest(
                        [
                            event.event_id,
                            task,
                            name,
                            version,
                            "pipeline-v1",
                            *([state] if state in {"unavailable", "error"} else []),
                        ]
                    ),
                    event_id=event.event_id,
                    task=task,
                    model=name,
                    version=version,
                    revision=version,
                    inferred_at=utc_now(),
                    duration_ms=(perf_counter() - started) * 1000,
                    label=label,
                    confidence=score,
                    calibrated_confidence=probability,
                    status=state,
                    language=lang,
                    source=event.source,
                    topics=event.matched_topics,
                    event_time=published,
                    is_synthetic=event.is_synthetic,
                    output=payload,
                )
            )

        def value(payload, label=None, score=None, probability=None, state="ok"):
            return payload, label, score, probability, state

        def baseline():
            scores = self.vader.polarity_scores(clean(text, "vader"))
            return value(
                scores, vader_label(scores["compound"]), state="review" if lang != "en" else "ok"
            )

        def logistic():
            source = clean(text, "twitter")
            raw = self.model.predict_proba([source])
            p = calibrated(raw, self.manifest["temperature"])[0]
            index = int(p.argmax())
            return value(
                {
                    "probabilities": dict(zip(LABELS, p.tolist(), strict=True)),
                    "contributions": explain(self.model, source, index),
                },
                LABELS[index],
                float(raw[0][index]),
                float(p[index]),
                "review" if p[index] < self.config.min_confidence or lang != "en" else "ok",
            )

        def roberta(key="sentiment"):
            p = self.pretrained.sentiment([clean(text, "twitter")], key)[0]
            index = int(p.argmax())
            return value(
                {"scores": dict(zip(LABELS, p.tolist(), strict=True))},
                LABELS[index],
                float(p[index]),
                state=("review" if p[index] < self.config.min_confidence or lang != "en" else "ok"),
            )

        emit(
            "language",
            "langdetect",
            "1.0.9",
            lambda: value(
                {"detector_score": language_score}, lang, state="review" if lang == "und" else "ok"
            ),
        )
        emit("sentiment", "vader", "3.3.2", baseline)
        if self.model is not None and lang in {"en", "und"}:
            emit("sentiment", "logistic", self.manifest["version"], logistic)
        emit(
            "aspects",
            "clause-vader",
            "1.0",
            lambda: value(
                {"items": aspects(text, self.vader)}, state="review" if lang != "en" else "ok"
            ),
        )

        def keywords():
            from collections import Counter

            from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

            counts = Counter(
                w
                for w in WORDS.findall(clean(text, "classical").lower())
                if w not in ENGLISH_STOP_WORDS and len(w) > 2
            )
            return value(
                {
                    "items": [
                        {"keyword": word, "count": count} for word, count in counts.most_common(8)
                    ]
                }
            )

        emit("keywords", "token-frequency", "1.0", keywords)

        def transformer(task, key, operation):
            model = catalogue()[key]
            emit(task, model["name"], model["revision"], operation)

        if self.config.profile != "lightweight":
            if lang in {"en", "und"}:
                transformer("sentiment", "sentiment", roberta)
            elif lang in {"ar", "de", "es", "fr", "hi", "it", "pt"}:
                transformer("sentiment", "multilingual", lambda: roberta("multilingual"))
            transformer(
                "embedding",
                "embedding",
                lambda: value(
                    {"vector": self.pretrained.embeddings([text])[0], "dimension": 384},
                    state="review" if lang != "en" else "ok",
                ),
            )
        if self.config.profile in {"advanced", "research"} and lang in {"en", "und"}:
            transformer(
                "emotions",
                "emotion",
                lambda: value(
                    {"items": self.pretrained.emotions([text])[0]},
                    state="review" if lang != "en" else "ok",
                ),
            )
            transformer(
                "entities",
                "ner",
                lambda: value(
                    {"items": self.pretrained.entities(text), "offset_basis": "normalized input"},
                    state="review" if lang != "en" else "ok",
                ),
            )
        return outputs
