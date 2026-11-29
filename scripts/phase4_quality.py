"""Run Great Expectations against minimized evidence presence and identity data."""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path


def validate(path: Path, duplicate: bool) -> dict:
    os.environ["GX_ANALYTICS_ENABLED"] = "false"
    import great_expectations as gx
    import pandas as pd

    contents = path.read_bytes()
    snapshot = sha256(contents).hexdigest()
    payload = json.loads(contents)
    if payload["schema"] != 1 or path.stem != snapshot:
        raise ValueError("Expected a content-addressed evidence v1 snapshot")
    rows = [
        {
            "chunk_key": f"{row['event_id']}:{row['chunk']}",
            "title_length": len(row["title"]),
            "excerpt_length": len(row["excerpt"]),
        }
        for row in payload["evidence"]
    ]
    if duplicate:
        rows.append(rows[0])
    data = pd.DataFrame(rows, columns=["chunk_key", "title_length", "excerpt_length"])
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas(name="evidence")
    batch = source.add_dataframe_asset(name="metadata").add_batch_definition_whole_dataframe("all")
    suite = context.suites.add(gx.ExpectationSuite(name="evidence-v1"))
    for expectation in (
        gx.expectations.ExpectTableRowCountToBeBetween(min_value=1),
        gx.expectations.ExpectColumnValuesToBeUnique(column="chunk_key"),
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="title_length", min_value=1, max_value=500
        ),
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="excerpt_length", min_value=0, max_value=1000
        ),
    ):
        suite.add_expectation(expectation)
    definition = context.validation_definitions.add(
        gx.ValidationDefinition(name="evidence-validation", data=batch, suite=suite)
    )
    result = definition.run(batch_parameters={"dataframe": data}, result_format="BOOLEAN_ONLY")
    return {
        "snapshot": snapshot,
        "injected_duplicate": duplicate,
        "success": result.success,
        "statistics": result.statistics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--inject-duplicate", action="store_true")
    args = parser.parse_args()
    result = validate(args.snapshot, args.inject_duplicate)
    print(json.dumps(result, indent=2))
    return int(not result["success"])


if __name__ == "__main__":
    raise SystemExit(main())
