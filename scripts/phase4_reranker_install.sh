#!/usr/bin/env bash
set -euo pipefail
root="$PWD/data/phase4-runtime/reranker"
mkdir -p "$root"
repository=cross-encoder/ms-marco-MiniLM-L6-v2
revision=233902d25c440f23af6f7d6e94d2946bac0bee0a
printf '%s\n' "$revision" > "$root/revision.txt"
for file in config.json model.safetensors tokenizer.json tokenizer_config.json; do
  curl -fLSs --retry 2 --max-time 120 "https://huggingface.co/$repository/resolve/$revision/$file" -o "$root/$file.part"
  mv "$root/$file.part" "$root/$file"
done
