"""Generate only synthetic assets for the independently hosted static replay."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from phase5_serve import TOPICS, seed

from livelens.intelligence.dashboard import summarize
from livelens.intelligence.retrieval import Index


def main() -> None:
    with TemporaryDirectory(dir="data") as directory:
        root = Path(directory)
        seed(root)
        index = Index.load(root)
        fixture = {
            "dashboard": summarize(index, limit=100).model_dump(mode="json"),
            "topics": {topic: summarize(index, topic).model_dump(mode="json") for topic in TOPICS},
            "example": json.loads(Path("reports/phase4/api-example.json").read_bytes()),
        }
    destination = Path("data/phase5-public/demo.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(fixture), encoding="utf-8")


if __name__ == "__main__":
    main()
