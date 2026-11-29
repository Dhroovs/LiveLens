"""Held-out transformer evaluation and a reproducible compact fine-tuning run."""

import json
from pathlib import Path
from time import perf_counter

from livelens.ai.models import Pretrained, catalogue, model_path
from livelens.ai.training import LABELS, dataset, log_result, metrics, subset


def compare(config, output: Path):
    report = json.loads(output.read_text(encoding="utf-8"))
    sets, _ = dataset(config.root, catalogue()["tweeteval"], False)
    test = subset(sets["test"], report["splits"]["test"], report["seed"])
    texts, gold = zip(*test, strict=True)
    models = Pretrained(config)
    warm_start = perf_counter()
    models.load("sentiment")
    load_seconds = perf_counter() - warm_start
    begin = perf_counter()
    import numpy as np

    probabilities = np.concatenate(
        [
            models.sentiment(list(texts[i : i + config.batch_size]))
            for i in range(0, len(texts), config.batch_size)
        ]
    )
    result = metrics(gold, probabilities.argmax(axis=1), perf_counter() - begin, probabilities)
    model = catalogue()["sentiment"]
    result.update(
        load_seconds=load_seconds,
        model_revision=model["revision"],
        artifact_bytes=(model_path(config, "sentiment") / model["weight"]).stat().st_size,
    )
    result["run_id"] = log_result(
        config,
        "transformer-sentiment",
        {
            "model": model["name"],
            "revision": model["revision"],
            "sample": len(test),
            "dataset_revision": catalogue()["tweeteval"],
        },
        result,
    )
    report["models"]["roberta"] = result
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return result


def fine_tune(config, output: Path, train_size=600, epochs=2, seed=42):
    import numpy as np
    import torch
    from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast

    backend = Pretrained(config)
    device = backend.device()
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    sets, _ = dataset(config.root, catalogue()["tweeteval"], False)
    path = model_path(config, "tiny")
    pretrained = catalogue()["tiny"]
    tokenizer = BertTokenizerFast.from_pretrained(path, local_files_only=True)
    architecture = BertConfig.from_json_file(str(path / "config.json"))
    architecture.num_labels = 3
    architecture.id2label = dict(enumerate(LABELS))
    architecture.label2id = {label: index for index, label in enumerate(LABELS)}
    model = BertForSequenceClassification.from_pretrained(
        path,
        config=architecture,
        local_files_only=True,
        use_safetensors=False,
    ).to(device)

    def batch(rows):
        texts, labels = zip(*rows, strict=True)
        encoded = tokenizer(
            list(texts), padding=True, truncation=True, max_length=96, return_tensors="pt"
        ).to(device)
        return {**encoded, "labels": torch.as_tensor(labels, device=device)}

    def evaluate(rows):
        model.eval()
        losses, probabilities = [], []
        with torch.inference_mode():
            for index in range(0, len(rows), config.batch_size):
                result = model(**batch(rows[index : index + config.batch_size]))
                probabilities.extend(result.logits.softmax(-1).cpu().numpy())
                losses.append(float(result.loss))
        return np.array(probabilities), float(np.mean(losses))

    def optimize(rows):
        model.train()
        losses = []
        for index in range(0, len(rows), config.batch_size):
            optimizer.zero_grad(set_to_none=True)
            result = model(**batch(rows[index : index + config.batch_size]))
            result.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            losses.append(float(result.loss.detach()))
        return float(np.mean(losses))

    learning_rate = 5e-5
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
    schedule = torch.optim.lr_scheduler.ExponentialLR(optimizer, gamma=0.85)
    training = subset(sets["train"], train_size, seed)
    validation = subset(sets["val"], 250, seed)
    test = subset(sets["test"], 600, seed)
    history = []
    best_loss = float("inf")
    checkpoint = config.root / "fine-tuned" / f"bert-tiny-{seed}-{train_size}-{epochs}"
    best = None
    for epoch in range(epochs):
        train_loss = optimize([training[i] for i in rng.permutation(len(training))])
        val_p, val_loss = evaluate(validation)
        history.append(
            {
                "epoch": epoch + 1,
                "training_loss": train_loss,
                "validation_loss": val_loss,
                "validation_accuracy": float(
                    np.mean(val_p.argmax(1) == [y for _, y in validation])
                ),
                "learning_rate": optimizer.param_groups[0]["lr"],
            }
        )
        schedule.step()
        if val_loss < best_loss:
            best_loss = val_loss
            best = {
                name: weight.detach().cpu().clone() for name, weight in model.state_dict().items()
            }
    model.load_state_dict(best)
    model.save_pretrained(checkpoint, safe_serialization=True)
    tokenizer.save_pretrained(checkpoint)
    begin = perf_counter()
    p, _ = evaluate(test)
    results = metrics([y for _, y in test], p.argmax(1), perf_counter() - begin, p)
    results["history"] = history
    results["artifact_bytes"] = (checkpoint / "model.safetensors").stat().st_size
    results["run_id"] = log_result(
        config,
        "fine-tuning",
        {
            "model": pretrained["name"],
            "base_revision": pretrained["revision"],
            "seed": seed,
            "epochs": epochs,
            "learning_rate": learning_rate,
            "batch_size": config.batch_size,
            "training": len(training),
            "validation": len(validation),
            "test": len(test),
        },
        results,
        checkpoint / "model.safetensors",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results
