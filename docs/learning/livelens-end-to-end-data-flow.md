# LiveLens end-to-end data flow

Approved connectors and the simulator emit Event v1.0. The Phase 1 outbox publishes local Bronze files and can additionally require Kafka acknowledgements. Spark validates the Kafka stream, publishes normalized events and writes Silver facts and receipts. Phase 3 independently enriches validated events and publishes predictions with stable model identities. PostgreSQL Gold views aggregate the source facts and prediction dimensions.

The evidence service builds bounded snapshots from the local Bronze archive. Search and Copilot query a specific snapshot, and reports attach the snapshot digest to a closed interval. Airflow executes quality, reporting and warehouse jobs. Prometheus scrapes the API counters and Grafana reads those series.

See the [Phase 2 streaming architecture](../architecture/streaming-architecture.md), [Phase 3 intelligence architecture](../architecture/ai-architecture.md) and [Phase 4 architecture](../architecture/genai-architecture.md).
