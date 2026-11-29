"""Export the internal Phase 4 OpenAPI contract for frontend integration."""

import json
from pathlib import Path

from livelens.intelligence.api import create_app


def main() -> None:
    path = Path("docs/architecture/phase4-openapi.json")
    path.write_text(
        json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
