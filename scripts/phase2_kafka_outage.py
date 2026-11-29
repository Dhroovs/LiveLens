"""Prove producer recovery against a fresh, isolated Docker Kafka broker."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4


def main():
    token = f"outage-{uuid4().hex[:12]}"
    root = Path("data/streaming") / token
    root.mkdir(parents=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        **os.environ,
        "LIVELENS_KAFKA_HOST_PORT": str(port),
        "LIVELENS_STREAM_BOOTSTRAP": f"127.0.0.1:{port}",
        "LIVELENS_STREAM_PREFIX": token,
        "LIVELENS_STREAM_TIMEOUT_MS": "4000",
        "LIVELENS_DATA_DIR": str(root / "bronze-run"),
        "LIVELENS_STORAGE": "local",
    }
    compose = ["docker", "compose", "--project-name", token, "--profile", "core"]

    def lens(*args, check=True):
        return subprocess.run(
            [sys.executable, "-m", "livelens.cli", *args],
            env=env,
            text=True,
            capture_output=True,
            check=check,
        )

    attempt = ("simulate", "--sink", "kafka", "--count", "25", "--seed", "317", "--run-id", token)
    started = time.monotonic()
    result = lens(*attempt, check=False)
    if result.returncode == 0 or "Kafka delivery incomplete" not in result.stderr:
        raise RuntimeError("Expected an acknowledged Kafka delivery failure before broker startup")
    (root / "pending.json").write_text(lens("stats").stdout, encoding="utf-8")
    try:
        subprocess.run([*compose, "up", "-d", "--wait", "kafka"], env=env, check=True)
        lens("kafka", "init")
        (root / "retry.json").write_text(lens(*attempt).stdout, encoding="utf-8")
        (root / "after.json").write_text(lens("stats").stdout, encoding="utf-8")
        subprocess.run(
            [
                sys.executable,
                "scripts/phase2_outbox_report.py",
                str(root),
                str(round(time.monotonic() - started)),
                "--output",
                str(root / "report.json"),
            ],
            check=True,
        )
    finally:
        subprocess.run([*compose, "stop", "kafka"], env=env, check=False)
    print(json.dumps(json.loads((root / "report.json").read_text(encoding="utf-8")), indent=2))


if __name__ == "__main__":
    main()
