#!/usr/bin/env bash
set -euo pipefail
export LIVELENS_REPOSITORY="$PWD"
export LIVELENS_PHASE4_ROOT="$PWD/data/phase4-runtime/evidence"
export LIVELENS_BRONZE="$LIVELENS_PHASE4_ROOT/bronze"
export LIVELENS_JOB_PYTHON=${LIVELENS_JOB_PYTHON:-"$PWD/.venv/bin/python"}
export LIVELENS_DBT="$PWD/data/phase4-runtime/dbt/bin/dbt"
export PYTHONPATH="$PWD/src"
export DBT_SEND_ANONYMOUS_USAGE_STATS=false
export DBT_TARGET_PATH="$PWD/data/phase4-runtime/dbt-target"
export DBT_LOG_PATH="$PWD/data/phase4-runtime/dbt-logs"
export AIRFLOW_HOME="$PWD/data/phase4-runtime/airflow-home"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/orchestration/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=false
airflow="$PWD/data/phase4-runtime/airflow/bin/airflow"

case "${1:?select model, dbt or airflow}" in
  model)
    export LIVELENS_PHASE4_DENSE=1
    export LIVELENS_LOCAL_MODEL="$PWD/data/phase4-runtime/smollm"
    "$LIVELENS_JOB_PYTHON" scripts/phase4_demo.py --root "$LIVELENS_PHASE4_ROOT" --output "${LIVELENS_MODEL_REPORT:-reports/phase4/local-model.json}"
    ;;
  dbt)
    : "${POSTGRES_PASSWORD:?set the local warehouse password}"
    "$LIVELENS_DBT" build --project-dir warehouse --profiles-dir warehouse
    ;;
  airflow)
    : "${POSTGRES_PASSWORD:?set the local warehouse password}"
    "$airflow" db migrate
    "$airflow" dags list-import-errors
    "$airflow" dags test livelens_evidence 2026-01-02T00:00:00+00:00
    "$airflow" dags test livelens_gold 2026-01-02T00:00:00+00:00
    ;;
esac
