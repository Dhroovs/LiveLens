"""Verify the Gold reader against an already migrated local test warehouse."""

import json
import os
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

from psycopg import connect, errors, sql
from psycopg.conninfo import make_conninfo

from livelens.intelligence.operations import AnalyticsRequest, analytics
from livelens.intelligence.retrieval import Index


def main() -> None:
    options = {
        "host": "127.0.0.1",
        "port": os.getenv("POSTGRES_PORT", "5432"),
        "dbname": os.getenv("POSTGRES_DB", "livelens"),
    }
    owner = make_conninfo(
        **options,
        user=os.getenv("POSTGRES_USER", "livelens"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
    )
    name = "livelens_test_" + uuid4().hex[:12]
    password = token_urlsafe(25)
    role = sql.Identifier(name)
    reader = make_conninfo(**options, user=name, password=password)
    index = Index.load(Path("data/phase4-runtime/evidence"))
    with connect(owner, autocommit=True) as connection:
        connection.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(password))
        )
        try:
            connection.execute(sql.SQL("GRANT USAGE ON SCHEMA gold TO {}").format(role))
            connection.execute(
                sql.SQL(
                    "GRANT SELECT ON gold.gold_daily_sources, gold.gold_daily_topics TO {}"
                ).format(role)
            )
            os.environ["LIVELENS_GOLD_READ_DSN"] = reader
            results = {
                question: len(
                    analytics(index, AnalyticsRequest(query=question, backend="warehouse")).rows
                )
                for question in ("top topics", "events by source", "daily event timeline")
            }
            with connect(reader, autocommit=True) as verifier:
                try:
                    verifier.execute("SELECT event_id FROM public.fact_events LIMIT 1")
                except errors.InsufficientPrivilege:
                    results["silver_access_denied"] = True
                else:
                    raise RuntimeError("Temporary reader had Silver access")
            print(json.dumps(results, indent=2))
        finally:
            connection.execute(
                sql.SQL(
                    "REVOKE SELECT ON gold.gold_daily_sources, gold.gold_daily_topics FROM {}"
                ).format(role)
            )
            connection.execute(sql.SQL("REVOKE USAGE ON SCHEMA gold FROM {}").format(role))
            connection.execute(sql.SQL("DROP ROLE {}").format(role))


if __name__ == "__main__":
    main()
