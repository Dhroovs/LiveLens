#!/usr/bin/env bash
set -euo pipefail
export LIVELENS_REPOSITORY="$PWD"
runtime="$PWD/data/phase4-runtime"
export LIVELENS_PHASE4_ROOT=$(mktemp -d "$runtime/airflow-recovery.XXXXXX")
export LIVELENS_BRONZE="$LIVELENS_PHASE4_ROOT/bronze"
export LIVELENS_JOB_PYTHON=${LIVELENS_JOB_PYTHON:-"$PWD/.venv/bin/python"}
export PYTHONPATH="$PWD/src"
export AIRFLOW_HOME="$runtime/airflow-home"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/orchestration/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=false
airflow="$runtime/airflow/bin/airflow"
log="$LIVELENS_PHASE4_ROOT/recovery.log"
test -f "$runtime/evidence/bronze/fixture.jsonl"
"$airflow" dags test livelens_evidence 2026-01-02T00:00:00+00:00 > "$log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for (( attempt=0; attempt<120; attempt++ )); do
  if grep -q 'up_for_retry' "$log"; then
    mkdir -p "$LIVELENS_BRONZE"
    cp "$runtime/evidence/bronze/fixture.jsonl" "$LIVELENS_BRONZE/fixture.jsonl"
    break
  fi
  if ! kill -0 "$pid" 2>/dev/null; then break; fi
  sleep 1
done
wait "$pid"
grep -q 'up_for_retry' "$log"
grep -q 'state=success' "$log"
grep -q '"events": 5' "$LIVELENS_PHASE4_ROOT"/reports/*.json
printf 'Airflow retried a failed refresh and published a five-event report.\n'
