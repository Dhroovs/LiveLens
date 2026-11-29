#!/usr/bin/env bash
set -euo pipefail
export LIVELENS_JOB_PYTHON=${LIVELENS_JOB_PYTHON:-"$PWD/.venv/bin/python"}
export PYTHONPATH="$PWD/src"
runtime="$PWD/data/phase4-runtime"
mkdir -p "$runtime"
"$LIVELENS_JOB_PYTHON" -m livelens.cli intelligence doctor
"$LIVELENS_JOB_PYTHON" scripts/phase4_demo.py --root "$runtime/evidence" --output "$runtime/offline.json"
if [[ "${1:-}" == "--services" ]]; then
  : "${POSTGRES_PASSWORD:?start the Phase 2 and Phase 3 warehouse first}"
  "$LIVELENS_JOB_PYTHON" scripts/phase3_stream_demo.py --output "$runtime/upstream.json"
  LIVELENS_MODEL_REPORT="$runtime/combined-model.json" bash scripts/phase4_verify_services.sh model
  bash scripts/phase4_verify_services.sh airflow
  bash scripts/phase4_airflow_recovery.sh
  version=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$runtime/evidence/current.json")
  "$runtime/dbt/bin/python" scripts/phase4_quality.py "$runtime/evidence/snapshots/$version.json"
  "$LIVELENS_JOB_PYTHON" scripts/phase4_gold_reader.py
  bash scripts/phase4_metrics_demo.sh
fi
"$LIVELENS_JOB_PYTHON" -m ruff check .
"$LIVELENS_JOB_PYTHON" -m ruff format --check .
test_root=$(mktemp -d "$runtime/tests.XXXXXX")
"$LIVELENS_JOB_PYTHON" -m pytest -q --basetemp "$test_root"
