"""Offline cross-encoder reranking over a small candidate set."""

from functools import cached_property
from pathlib import Path

from livelens.intelligence.retrieval import Hit


class Reranker:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.revision = (path / "revision.txt").read_text(encoding="utf-8").strip()

    @cached_property
    def runtime(self):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        torch.set_num_threads(2)
        tokenizer = AutoTokenizer.from_pretrained(self.path, local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(
            self.path, local_files_only=True, use_safetensors=True
        ).eval()
        return torch, tokenizer, model

    def rank(self, query: str, hits: list[Hit]) -> list[Hit]:
        if not hits:
            return []
        torch, tokenizer, model = self.runtime
        inputs = tokenizer(
            [query] * len(hits),
            [f"{hit.evidence.title} {hit.evidence.excerpt}" for hit in hits],
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt",
        )
        with torch.inference_mode():
            scores = model(**inputs).logits.flatten().tolist()
        scored = [
            hit.model_copy(update={"rerank_score": score})
            for hit, score in zip(hits, scores, strict=True)
        ]
        return sorted(scored, key=lambda hit: (-hit.rerank_score, hit.id))
