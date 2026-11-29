# Phase 1 local ingestion benchmark

Measured on 29 November 2026 using Windows 11 build 26200, an Intel family 6 model 170 processor with 22 logical CPUs, and Python 3.13.14. Each run used the malformed simulator scenario with seed 42, a batch size of 250 and a fresh local SQLite ledger. The process ran 100 unmeasured warmup slots.

| Simulator slots | Arrivals | Seconds | Arrivals/s | Accepted | Duplicates | Rejected | Artifact bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 110 | 0.0340 | 3,239.6 | 70 | 10 | 30 | 68,068 |
| 1,000 | 1,100 | 0.2546 | 4,320.1 | 700 | 100 | 300 | 652,614 |
| 10,000 | 11,000 | 3.3212 | 3,312.0 | 7,000 | 1,000 | 3,000 | 6,510,712 |
| 100,000 | 110,000 | 45.5830 | 2,413.2 | 70,000 | 10,000 | 30,000 | 65,289,173 |

| Slots | Mean validation (ms) | P95 validation (ms) | Mean to batch completion (ms) | P95 to batch completion (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.1131 | 0.2127 | 26.46 | 31.73 |
| 1,000 | 0.1158 | 0.1868 | 38.24 | 52.05 |
| 10,000 | 0.1337 | 0.2426 | 56.82 | 86.18 |
| 100,000 | 0.1518 | 0.2761 | 82.18 | 116.79 |

Arrivals count duplicate emissions as well as primary slots. Validation latency covers decoding, validation and routing into an in-memory batch. Time to batch completion starts when each record begins validation and ends after SQLite and storage publication finish. Throughput covers local validation, deduplication and file writes. Artifact bytes include Bronze and quarantine files and exclude SQLite. Live API and MinIO latency are outside this benchmark.

The separate 1,000-slot memory run measured 1,235,706 bytes of peak traced Python allocations, approximately 1.18 MiB. Tracing adds runtime overhead and does not capture native Arrow allocations or total process memory.

[Throughput measurements](benchmark.json) · [Memory measurements](memory-benchmark.json)
