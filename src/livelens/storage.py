"""Publish immutable, partitioned artifacts for a durable SQLite batch."""

import io
import json
import os
import tempfile
from pathlib import Path
from typing import Protocol

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.config import Config

from livelens.schema import Event


class EventSink(Protocol):
    def write(self, key: str, data: bytes) -> None: ...

    def health(self) -> None: ...


class LocalSink:
    def __init__(self, root: Path):
        self.root = root

    def health(self):
        self.root.mkdir(parents=True, exist_ok=True)

    def write(self, key, data):
        path = self.root / key
        if os.name == "nt":
            absolute = str(path.resolve())
            if not absolute.startswith("\\\\?\\"):
                prefix = "\\\\?\\UNC\\" if absolute.startswith("\\\\") else "\\\\?\\"
                path = Path(prefix + (absolute.removeprefix("\\\\")))
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name)
            try:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
                handle.close()
                temp.replace(path)
            finally:
                handle.close()
                temp.unlink(missing_ok=True)


class ObjectSink:
    def __init__(self, timeout):
        if not os.getenv("MINIO_ROOT_USER") or not os.getenv("MINIO_ROOT_PASSWORD"):
            raise ValueError("Set MINIO_ROOT_USER and MINIO_ROOT_PASSWORD first")
        self.bucket = os.getenv("LIVELENS_S3_BUCKET", "livelens")
        self.client = boto3.client(
            "s3",
            endpoint_url=os.getenv("LIVELENS_S3_ENDPOINT", "http://127.0.0.1:9000"),
            aws_access_key_id=os.environ["MINIO_ROOT_USER"],
            aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
            region_name="us-east-1",
            config=Config(
                s3={"addressing_style": "path"},
                connect_timeout=timeout,
                read_timeout=timeout,
                retries={"total_max_attempts": 2},
            ),
        )

    def health(self):
        from botocore.exceptions import ClientError

        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            self.client.create_bucket(Bucket=self.bucket)
            self.client.head_bucket(Bucket=self.bucket)

    def write(self, key, data):
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)


def jsonl(rows):
    return "".join(json.dumps(row, ensure_ascii=True, default=str) + "\n" for row in rows).encode()


def parquet(rows):
    mapped = []
    for row in rows:
        event = Event.model_validate(row)
        values = event.model_dump(mode="json")
        values["published_at"] = event.published_at
        values["ingested_at"] = event.ingested_at
        values["source_metadata"] = json.dumps(event.source_metadata, sort_keys=True)
        mapped.append(values)
    strings = [
        "event_id",
        "schema_version",
        "source",
        "source_record_id",
        "event_type",
        "title",
        "content",
        "canonical_url",
        "source_metadata",
        "content_hash",
    ]
    schema = pa.schema(
        [(name, pa.string()) for name in strings]
        + [(name, pa.timestamp("us", tz="UTC")) for name in ("published_at", "ingested_at")]
        + [("matched_topics", pa.list_(pa.string())), ("is_synthetic", pa.bool_())]
    )
    output = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(mapped, schema=schema), output, compression="zstd")
    return output.getvalue()


def publish(sink, batch, payload):
    from collections import defaultdict

    partitions = defaultdict(list)
    for event in payload["events"]:
        stamp = event["ingested_at"]
        partitions[f"bronze/source={event['source']}/date={stamp[:10]}/hour={stamp[11:13]}"].append(
            event
        )
    size = 0
    files = 0

    def write(key, data):
        nonlocal size, files
        sink.write(key, data)
        files += 1
        size += len(data)

    for prefix, rows in partitions.items():
        write(f"{prefix}/part-{batch}.jsonl", jsonl(rows))
        write(f"{prefix}/part-{batch}.parquet", parquet(rows))
    for zone in ("raw", "quarantine"):
        if payload[zone]:
            prefix = f"{zone}/source={payload['source']}/date={payload['date']}"
            write(f"{prefix}/part-{batch}.jsonl", jsonl(payload[zone]))
    return size, files
