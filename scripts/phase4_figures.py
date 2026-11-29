"""Export measured retrieval and answer latency from the Phase 4 lab."""

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("reports/phase4/local-model.json"))
    parser.add_argument("--output", type=Path, default=Path("reports/phase4/latency.png"))
    args = parser.parse_args()

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    report = json.loads(args.input.read_bytes())
    retrieval = report["retrieval"]
    answers = report["answers"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    left.bar(
        [name.replace("_", " ") for name in retrieval],
        [item["median_ms"] for item in retrieval.values()],
        color="#14746f",
    )
    left.set_title("Retrieval median per query")
    left.set_ylabel("Milliseconds (log scale)")
    left.set_yscale("log")
    right.bar(
        ["Cold start", "Warm 1", "Warm 2", "Warm 3"],
        [item["elapsed_ms"] / 1000 for item in answers],
        color=["#14746f" if item["answer_match"] else "#a04b31" for item in answers],
    )
    right.set_title("CPU Copilot by request")
    right.set_ylabel("Seconds")
    fig.suptitle("LiveLens Phase 4 · five synthetic events and four questions")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
