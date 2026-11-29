"""Build and validate Gold views after warehouse delivery."""

from datetime import UTC, datetime, timedelta
from os import environ
from pathlib import Path
from subprocess import run

from airflow.sdk import dag, task


@dag(
    dag_id="livelens_gold",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(seconds=30),
        "execution_timeout": timedelta(minutes=4),
    },
)
def gold_workflow():
    @task
    def build() -> None:
        project = Path(environ["LIVELENS_REPOSITORY"]).resolve() / "warehouse"
        run(
            [
                environ["LIVELENS_DBT"],
                "build",
                "--project-dir",
                str(project),
                "--profiles-dir",
                str(project),
            ],
            cwd=project,
            check=True,
            timeout=180,
        )

    build()


gold_workflow()
