"""Run an isolated before/after index experiment on real pipeline event IDs."""

import argparse
import json
from pathlib import Path

import sqlalchemy as sa

from livelens.streaming import database
from livelens.streaming.config import database_url, settings


def run(engine):
    # PostgreSQL temporary relations are private to this transaction and session.
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "CREATE TEMP TABLE sample_events ON COMMIT DROP "
                "AS SELECT event_id, source, event_time FROM fact_events"
            )
        )
        conn.execute(sa.text("ANALYZE sample_events"))
        rows = conn.execute(sa.text("SELECT count(*) FROM sample_events")).scalar_one()
        if rows == 0:
            raise ValueError("Ingest demo or benchmark events before measuring query plans")
        statement = sa.text(
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "
            "SELECT event_id FROM sample_events ORDER BY event_id LIMIT 20"
        )
        before = conn.execute(statement).scalar_one()
        conn.execute(sa.text("CREATE INDEX ON sample_events (event_id)"))
        # A temporary table can be scanned via a covering index without preexisting production data.
        conn.execute(sa.text("ANALYZE sample_events"))
        after = conn.execute(statement).scalar_one()
        return {"input_rows": rows, "before": before, "after": after}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("reports/phase2/query-plan.json"))
    args = parser.parse_args()
    settings()
    engine = database.create_engine(database_url())
    try:
        result = run(engine)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Measured {result['input_rows']} rows. Results saved to {args.output}.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
