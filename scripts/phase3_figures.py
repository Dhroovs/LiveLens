"""Export reviewable charts from Phase 3 measurements."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reports", type=Path, default=Path("reports/phase3"))
    path = cli.parse_args().reports

    def report(name):
        return json.loads((path / name).read_text(encoding="utf-8"))

    sentiment = report("sentiment.json")
    models = sentiment["models"]
    names = list(models)
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    axes[0, 0].bar(names, [models[m]["macro_f1"] for m in names], color="#007AFF")
    axes[0, 0].set_title(f"TweetEval macro F1 | {sentiment['splits']['test']} held-out texts")
    axes[0, 0].set_ylim(0, 1)
    for model, metrics in models.items():
        axes[0, 1].scatter(metrics["texts_per_second"], metrics["macro_f1"], label=model)
    axes[0, 1].set_xlabel("Texts per second")
    axes[0, 1].set_ylabel("Macro F1")
    axes[0, 1].set_xscale("log")
    axes[0, 1].set_title("Measured model scoring speed")
    axes[0, 1].legend(fontsize=7)
    for key, legend in (("raw_reliability", "Raw"), ("reliability", "Temperature scaled")):
        bins = models["logistic"][key]["bins"]
        axes[1, 0].plot(
            [b["confidence"] for b in bins], [b["accuracy"] for b in bins], marker="o", label=legend
        )
    axes[1, 0].plot([0, 1], [0, 1], color="gray", linestyle="--")
    axes[1, 0].set(
        xlim=(0, 1),
        ylim=(0, 1),
        xlabel="Mean confidence",
        ylabel="Observed accuracy",
        title="Logistic regression reliability",
    )
    axes[1, 0].legend(fontsize=7)
    labels = sentiment["dataset"]["labels"]
    matrix = models["logistic"]["confusion"]
    axes[1, 1].imshow(matrix, cmap="Blues")
    axes[1, 1].set(
        xticks=range(3),
        yticks=range(3),
        xticklabels=labels,
        yticklabels=labels,
        xlabel="Predicted",
        ylabel="Actual",
        title="Logistic regression confusion matrix",
    )
    for row in range(3):
        for col in range(3):
            axes[1, 1].text(
                col,
                row,
                str(matrix[row][col]),
                ha="center",
                va="center",
                color="white" if matrix[row][col] > 90 else "black",
            )
    fig.savefig(path / "sentiment.png", dpi=150)
    plt.close(fig)

    if (path / "fine-tune.json").is_file():
        tiny = report("fine-tune.json")["history"]
        fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
        for key, label in (("training_loss", "Training"), ("validation_loss", "Validation")):
            ax.plot(
                [row["epoch"] for row in tiny], [row[key] for row in tiny], marker="o", label=label
            )
        ax.set(
            title="BERT-tiny on TweetEval",
            xlabel="Epoch",
            ylabel="Mean cross-entropy",
            xticks=[row["epoch"] for row in tiny],
        )
        ax.legend()
        fig.savefig(path / "fine-tune.png", dpi=150)
        plt.close(fig)

    if (path / "offline-demo.json").is_file():
        from livelens.ai.analytics import fixture_series

        observed = report("offline-demo.json")
        values = fixture_series()
        fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
        axes[0, 0].plot(values, color="#007AFF", label="Synthetic volume")
        alerts = observed["alerts"]
        axes[0, 0].scatter(
            [r["index"] for r in alerts],
            [r["value"] for r in alerts],
            color="#F59E0B",
            label="Flagged",
        )
        axes[0, 0].set(title="Controlled anomaly detection", xlabel="Observation", ylabel="Count")
        axes[0, 0].legend(fontsize=8)
        variants = observed["forecast"]["methods"]
        axes[0, 1].bar(list(variants), [m["mae"] for m in variants.values()], color="#14B8A6")
        axes[0, 1].set(title="Rolling forecast backtest", ylabel="MAE (events)")
        metrics = observed["retrieval_details"]
        axes[1, 0].bar(
            [row["domain"] for row in metrics],
            [row["precision_at_4"] for row in metrics],
            color="#8B5CF6",
        )
        axes[1, 0].set(title="Precision@4 | three authored queries", ylim=(0, 1.15))
        tasks = observed["task_statuses"]
        axes[1, 1].barh(
            list(tasks),
            [values.get("ok", 0) for values in tasks.values()],
            color="#007AFF",
            label="OK",
        )
        axes[1, 1].barh(
            list(tasks),
            [values.get("review", 0) for values in tasks.values()],
            left=[values.get("ok", 0) for values in tasks.values()],
            color="#F59E0B",
            label="Review",
        )
        axes[1, 1].set_title("Task status on 12 authored events")
        axes[1, 1].legend(fontsize=8)
        fig.savefig(path / "intelligence.png", dpi=150)
        plt.close(fig)

    if (path / "benchmark.json").is_file():
        measured = report("benchmark.json")
        fig, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")
        labels = [f"{row['events']:,}" for row in measured]
        axes[0].bar(labels, [row["events_per_second"] for row in measured], color="#14B8A6")
        axes[0].set(
            title="Synthetic enrichment throughput", xlabel="Events", ylabel="Events per second"
        )
        axes[1].bar(labels, [row["p95_ms"] for row in measured], color="#8B5CF6")
        axes[1].set(title="P95 per-event inference latency", xlabel="Events", ylabel="Milliseconds")
        fig.savefig(path / "benchmark.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    main()
