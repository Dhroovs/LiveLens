"""Run the complete offline demonstration in a fresh data directory."""

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

from analyze import analyze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Analysis output directory")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    data = root / "data" / f"demo-{uuid.uuid4().hex}"
    env = {**os.environ, "LIVELENS_STORAGE": "local", "LIVELENS_DATA_DIR": str(data)}

    def lens(*args, destination=data):
        print("livelens", *args, flush=True)
        result = subprocess.run(
            [sys.executable, "-m", "livelens.cli", *args],
            cwd=root,
            env={**env, "LIVELENS_DATA_DIR": str(destination)},
            check=True,
            capture_output=True,
            text=True,
        )
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="")
        print(result.stdout, end="")
        return json.loads(result.stdout)

    lens("doctor")
    assert lens("simulate", "--count", "1000", "--seed", "42")["accepted"] == 1000
    assert lens("inspect", "--limit", "1")["records"] == 1000
    assert lens("simulate", "--count", "1000", "--seed", "42")["duplicates"] == 1000
    malformed = lens("simulate", "--count", "40", "--seed", "42", "--scenario", "malformed")
    assert (malformed["accepted"], malformed["rejected"], malformed["duplicates"]) == (28, 12, 4)
    assert lens("quarantine", "--limit", "2")["records"] == 12
    assert lens("replay")["duplicates"] == 1028
    assert lens("stats")["recorded_ids"] == 1028
    restored = data / "restored"
    assert lens("replay", str(data / "bronze"), destination=restored)["accepted"] == 1028
    assert lens("stats", destination=restored)["pending_batches"] == 0
    summary = analyze(data, args.output or data / "analysis")
    assert summary["shape"] == summary["parquet_shape"]
    print(f"Verified {summary['shape'][0]} accepted records across JSONL and Parquet")
    print(f"Demo files: {data}")


if __name__ == "__main__":
    main()
