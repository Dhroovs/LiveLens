"""Execute and summarize the numbered intelligence SQL catalogue."""

import argparse
import json
import re
from pathlib import Path

import sqlalchemy as sa

from livelens.ai.config import settings
from livelens.ai.store import Warehouse
from livelens.streaming.config import database_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    store = Warehouse(settings().root, database_url())
    catalogue = Path("sql/ai/analytics.sql").read_text(encoding="utf-8")
    sections = re.split(r"^-- (\d+)\. (.+)\n", catalogue, flags=re.MULTILINE)[1:]
    rows = []
    with store.engine.connect() as conn:
        for index, name, query in zip(sections[::3], sections[1::3], sections[2::3], strict=True):
            result = conn.execute(sa.text(query.strip())).mappings().all()
            rows.append({"query": int(index), "name": name, "returned_rows": len(result)})
    data = json.dumps(rows, indent=2)
    if args.output:
        args.output.write_text(data + "\n", encoding="utf-8")
    print(data)


if __name__ == "__main__":
    main()
