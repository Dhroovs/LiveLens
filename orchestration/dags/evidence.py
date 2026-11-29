"""Refresh the knowledge base and report closed UTC intervals."""

import json
from datetime import UTC, datetime, timedelta
from os import environ
from pathlib import Path
from subprocess import PIPE, run

from airflow.sdk import dag, get_current_context, task


def cli(*arguments: str) -> dict:
    root = Path(environ["LIVELENS_REPOSITORY"]).resolve()
    process = run(
        [
            environ["LIVELENS_JOB_PYTHON"],
            "-m",
            "livelens.cli",
            "intelligence",
            "--root",
            environ["LIVELENS_PHASE4_ROOT"],
            *arguments,
        ],
        check=False,
        cwd=root,
        stdout=PIPE,
        encoding="utf-8",
        timeout=180,
    )
    print(process.stdout)
    process.check_returncode()
    return json.loads(process.stdout)


@dag(
    dag_id="livelens_evidence",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(seconds=30),
        "execution_timeout": timedelta(minutes=4),
    },
)
def evidence_workflow():
    @task
    def refresh() -> str:
        return cli("index", environ["LIVELENS_BRONZE"])["snapshot"]

    @task
    def validate(snapshot: str) -> str:
        cli("--version", snapshot, "quality")
        return snapshot

    @task
    def report(snapshot: str) -> None:
        context = get_current_context()
        end = context["data_interval_end"].date()
        start = (end - timedelta(days=1)).isoformat()
        cli("--version", snapshot, "report", start, end.isoformat())

    report(validate(refresh()))


evidence_workflow()
