"""Load pinned local artifacts and run CPU/GPU inference without remote code."""

import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from time import time

import requests
import yaml


def catalogue():
    path = Path(os.getenv("LIVELENS_CONFIG_DIR", "configs")) / "models.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def model_path(config, key):
    return config.root / "pretrained" / key / catalogue()[key]["revision"]


def download(config, key):
    model = catalogue()[key]
    path = model_path(config, key)
    path.mkdir(parents=True, exist_ok=True)
    base = "https://huggingface.co"
    response = requests.get(
        f"{base}/api/models/{model['name']}/revision/{model['revision']}", timeout=30
    )
    response.raise_for_status()
    files = {
        model["weight"],
        "config.json",
        "vocab.json",
        "vocab.txt",
        "merges.txt",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "sentencepiece.bpe.model",
        "added_tokens.json",
        "modules.json",
        "1_Pooling/config.json",
        "config_sentence_transformers.json",
    }
    for item in response.json()["siblings"]:
        name = item["rfilename"]
        if name not in files:
            continue
        destination = path / name
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        url = f"{base}/{model['name']}/resolve/{model['revision']}/{name}"
        with requests.get(
            url, params={"download": "true", "attempt": int(time())}, timeout=(15, 120), stream=True
        ) as response:
            response.raise_for_status()
            stage = destination.with_suffix(".part")
            with stage.open("wb") as stream:
                for chunk in response.iter_content(1024 * 1024):
                    stream.write(chunk)
            stage.replace(destination)
    if not (path / model["weight"]).is_file():
        raise RuntimeError("The pinned model revision did not provide the expected weight file")
    return path


def classical(config, version=None, name="logistic"):
    from skops.io import get_untrusted_types, load

    folder = config.root / "models"
    pointer = folder / "champion"
    if version is None and not pointer.is_file():
        return None, {}
    version = version or pointer.read_text(encoding="ascii").strip()
    if not re.fullmatch("[0-9a-f]{64}", version) or name not in {"logistic", "naive-bayes"}:
        raise ValueError("Unknown local model version")
    manifest = json.loads((folder / f"{name}-{version}.json").read_text(encoding="utf-8"))
    file = folder / f"{name}-{version}.skops"
    if hashlib.sha256(file.read_bytes()).hexdigest() != version:
        raise ValueError("Model artifact digest differs from the registry")
    if get_untrusted_types(file=file):
        raise ValueError("Model artifact contains unapproved types")
    return load(file), manifest


class Pretrained:
    def __init__(self, config):
        self.config = config
        self.loaded = {}
        self.cached_embedding = lru_cache(maxsize=256)(self.embed_one)

    def ready(self, key):
        return (model_path(self.config, key) / catalogue()[key]["weight"]).is_file()

    def device(self):
        import torch

        requested = os.getenv("LIVELENS_AI_DEVICE", "cpu")
        if (
            requested not in {"cpu", "cuda"}
            or requested == "cuda"
            and not torch.cuda.is_available()
        ):
            raise ValueError("Configured inference device is unavailable")
        torch.set_num_threads(self.config.threads)
        return requested

    def load(self, key):
        if key in self.loaded:
            return self.loaded[key]
        if not self.ready(key):
            raise ValueError(f"Download the pinned {key} model before enabling it")
        device = self.device()
        path = model_path(self.config, key)
        arguments = {"local_files_only": True, "trust_remote_code": False}
        if key == "embedding":
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(str(path), device=device, **arguments)
        else:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(path, **arguments)
            if key == "ner":
                from transformers import AutoModelForTokenClassification, pipeline

                transformer = AutoModelForTokenClassification.from_pretrained(
                    path, use_safetensors=True, **arguments
                )
                model = pipeline(
                    "token-classification",
                    model=transformer,
                    tokenizer=tokenizer,
                    aggregation_strategy="simple",
                    device=0 if device == "cuda" else -1,
                )
            else:
                transformer = (
                    AutoModelForSequenceClassification.from_pretrained(
                        path,
                        use_safetensors=catalogue()[key]["weight"].endswith("safetensors"),
                        **arguments,
                    )
                    .to(device)
                    .eval()
                )
                model = tokenizer, transformer
        self.loaded[key] = model
        return model

    def logits(self, key, texts):
        import torch

        tokenizer, model = self.load(key)
        inputs = tokenizer(
            texts, padding=True, truncation=True, max_length=128, return_tensors="pt"
        )
        with torch.inference_mode():
            logits = model(**{k: v.to(model.device) for k, v in inputs.items()}).logits
        labels = [model.config.id2label[i].lower() for i in range(model.config.num_labels)]
        return logits.cpu().numpy(), labels

    def sentiment(self, texts, key="sentiment"):
        from scipy.special import softmax

        from livelens.ai.training import LABELS

        scores, labels = self.logits(key, texts)
        return softmax(scores, axis=1)[:, [labels.index(label) for label in LABELS]]

    def emotions(self, texts):
        from scipy.special import expit

        scores, labels = self.logits("emotion", texts)
        return [
            [
                {"label": label, "score": float(score)}
                for label, score in sorted(zip(labels, row, strict=True), key=lambda pair: -pair[1])
                if score >= 0.4
            ]
            for row in expit(scores)
        ]

    def embed_one(self, text):
        return self.load("embedding").encode(text, normalize_embeddings=True).tolist()

    def embeddings(self, texts):
        if len(texts) == 1:
            return [self.cached_embedding(texts[0])]
        return (
            self.load("embedding")
            .encode(
                texts,
                batch_size=self.config.batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            .tolist()
        )

    def entities(self, text):
        # Bound the input for tokenizers without a finite configured context.
        return [
            {
                "text": text[item["start"] : item["end"]],
                "type": item["entity_group"],
                "start": item["start"],
                "end": item["end"],
                "normalized": text[item["start"] : item["end"]].casefold(),
                "score": float(item["score"]),
            }
            for item in self.load("ner")(text[:1200])
            if item["entity_group"] != "PER"
        ]
