"""Model-aware normalization and small, explicit language and aspect baselines."""

import html
import re
import unicodedata

URL = re.compile(r"https?://\S+", re.IGNORECASE)
MENTION = re.compile(r"(?<!\w)@[\w]+")
WORDS = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
ASPECTS = {
    "camera": r"\bcamera\b",
    "battery": r"\bbattery(?: life)?\b",
    "charging": r"\bcharg(?:ing|er|ers)\b",
    "price": r"\b(?:price|pricing|subscription|cost)\b",
    "security": r"\bsecurity\b",
    "latency": r"\b(?:latency|response time)\b",
    "support": r"\b(?:customer support|support team)\b",
}


def clean(text: str, mode: str = "transformer", max_chars: int = 4000) -> str:
    value = unicodedata.normalize("NFKC", html.unescape(text))
    value = "".join(
        c if not unicodedata.category(c).startswith("C") or c in "\n\t\u200d" else " "
        for c in value
    )
    if mode == "twitter":
        value = URL.sub("http", MENTION.sub("@user", value))
    elif mode != "transformer":
        value = URL.sub(" ", MENTION.sub(" ", value))
    return " ".join(value.split())[:max_chars].strip()


def language(text: str) -> tuple[str, float | None]:
    from langdetect import DetectorFactory, LangDetectException, detect_langs

    if len(WORDS.findall(text)) < 6:
        return "und", None
    DetectorFactory.seed = 42
    try:
        result = detect_langs(text)[0]
    except LangDetectException:
        return "und", None
    return (result.lang if result.prob >= 0.80 else "und"), float(result.prob)


def aspects(text: str, analyzer) -> list[dict]:
    results = []
    for piece in re.split(r"[.!?;]+|\b(?:but|however|although)\b", text, flags=re.IGNORECASE):
        for name, pattern in ASPECTS.items():
            if re.search(pattern, piece, re.IGNORECASE):
                score = analyzer.polarity_scores(piece)["compound"]
                results.append(
                    {
                        "aspect": name,
                        "label": vader_label(score),
                        "compound": score,
                        "method": "explicit-mention-clause",
                    }
                )
    return results


def vader_label(score: float) -> str:
    return "positive" if score >= 0.05 else "negative" if score <= -0.05 else "neutral"
