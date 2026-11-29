#!/bin/sh
set -eu
case "$LIVELENS_STREAM_PREFIX" in
  ""|*[!a-zA-Z0-9_-]*) exit 2 ;;
esac
for kind in events.raw events.validated events.dlq events.replay metrics.pipeline; do
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:29092 --create --if-not-exists \
    --topic "$LIVELENS_STREAM_PREFIX.$kind.v1" --partitions "$LIVELENS_STREAM_PARTITIONS" \
    --replication-factor 1 --config "retention.ms=$LIVELENS_STREAM_RETENTION_MS" \
    --config message.timestamp.type=LogAppendTime
done
