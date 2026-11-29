#!/usr/bin/env bash
set -euo pipefail
runtime="$PWD/data/phase4-runtime"
mkdir -p "$runtime"
uv="$PWD/data/p2-runtime/uv/uv"
if [[ ! -x "$uv" ]]; then uv=uv; fi
case "${1:?select model, airflow or dbt}" in
  model)
    mkdir -p "$runtime/smollm"
    model=https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct
    revision=a10cc1512eabd3dde888204e902eca88bddb4951
    printf '%s\n' "$revision" > "$runtime/smollm/revision.txt"
    for f in config.json generation_config.json model.safetensors tokenizer.json tokenizer_config.json special_tokens_map.json; do
      curl -fLSs --retry 2 --max-time 240 "$model/resolve/$revision/$f" -o "$runtime/smollm/$f.part"
      mv "$runtime/smollm/$f.part" "$runtime/smollm/$f"
    done
    ;;
  airflow)
    "$uv" venv --python 3.12 "$runtime/airflow"
    "$uv" pip install --python "$runtime/airflow/bin/python" 'apache-airflow==3.1.3' --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.1.3/constraints-3.12.txt
    ;;
  dbt)
    "$uv" venv --python 3.12 "$runtime/dbt"
    "$uv" pip install --python "$runtime/dbt/bin/python" -r requirements-phase4-warehouse.txt
    ;;
esac
