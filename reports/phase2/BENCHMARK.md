# Phase 2 streaming benchmark

Measured on 29 November 2026 in WSL Ubuntu 24.04 on the Windows development host. Kafka 4.0.0 used one broker and three partitions. Spark 4.3.0 used Java 21, `local[2]`, three shuffle partitions, a three-second trigger, and a 2,000-offset cap. PostgreSQL 16.15 and Silver Parquet ran on the same machine. The benchmark isolated the core query from the three stateful window queries. All records were synthetic.

| Events | Offered rate | Publish acknowledgements/s | Completion time (s) | Completed events/s | P50 (s) | P95 (s) | P99 (s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | Unrestricted | 5,022 | 11.84 | 84.5 | 2.28 | 12.04 | 12.04 |
| 10,000 | Unrestricted | 6,024 | 16.85 | 593.5 | 7.30 | 12.79 | 12.84 |
| 50,000 | Unrestricted | 5,909 | 77.63 | 644.1 | 35.27 | 63.13 | 66.73 |
| 100,000 | Unrestricted | 5,445 | 149.28 | 669.9 | 68.33 | 126.26 | 131.00 |
| 1,000 | 100/s | 99.9 | 14.14 | 70.7 | 2.09 | 3.27 | 3.27 |

Publish throughput measures acknowledgement of the input Kafka topic. Completion measures until PostgreSQL and Silver writes plus output acknowledgements were observed. Percentiles use the broker record timestamp until the Spark callback starts processing. They exclude sink time for that event. A 100/s offered workload reached 3.27 s P95 on that internal measure. The sustained unrestricted runs queued faster than the consumer could drain, and backlog increased observed latency. The small first case included Spark startup. The two clocks and sample boundaries differ, so the latency statistic is distinct from whole-run wall duration.

Reconciliation matched every acknowledged benchmark event across Kafka receipts, PostgreSQL facts and Silver files. The 100,000-event run stored 14,293,487 Silver Parquet bytes, approximately 13.63 MiB. It averaged 1,155.7 ms per warehouse write and 61.9 ms per Silver write across its micro-batches. The separate [demo](demo-reconciliation.json) measures invalid and duplicate classification. The [broker outage probe](outbox-recovery.json) measures durable recovery including separate broker startup.

## PostgreSQL index experiment

The experiment copied 162,076 actual warehouse facts into a temporary table and ran the same ordered query before and after indexing `event_id`. A sequential scan feeding a sort took 30.537 ms. The indexed plan used an index-only scan and took 0.092 ms. This narrow, ordered lookup benefited from the B-tree. Results include cache and planner effects and do not generalize to broad analytical scans. On insertion-heavy tables, every index adds maintenance and storage cost.

[Benchmark chart](streaming-benchmark.png) · [Unrestricted raw measurements](streaming-benchmark.json) · [Paced raw measurements](streaming-paced-benchmark.json) · [PostgreSQL query plans](query-plan.json)
