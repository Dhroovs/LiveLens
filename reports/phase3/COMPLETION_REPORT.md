# LiveLens Phase 3 completion report

Phase 3 adds an independently deployed AI worker, reproducible English sentiment experiments, a versioned warehouse, exact semantic search and local inference tooling. CPU training, Kafka, Spark, PostgreSQL and pgvector were verified natively under WSL. Phase 1 and Phase 2 retain their original input and output contracts.

## Prior-phase audit and environment

The initial Git tree was clean. Review covered the two completion reports, existing instructions and handoff, connectors, Spark jobs, contracts, outboxes, migrations, tests and Compose profiles. The offline audit reproduced a Windows path-length failure in an atomic Silver write. The shared local writer now uses extended-length Windows paths and unique sibling temporary files. The Phase 1 offline demo stored 1,028 records with quarantine and replay. A reconstructed isolated WSL runtime was used because the earlier scratch Python environment had expired.

Verification used Windows Python 3.13.14 for the offline suite and WSL Python 3.13.12 for the live stack. Ubuntu 24.04, OpenJDK 21, Kafka 4.0.0, Spark 4.3.0, PostgreSQL 16.15, pgvector 0.6.0, PyTorch 2.8.0 CPU, scikit-learn 1.7.2, Transformers 4.57.3 and MLflow 3.18.0 were exercised. WSL exposed 7,653 MiB of RAM and no CUDA device. Docker was unavailable.

## Measured sentiment quality

TweetEval sentiment files came from pinned revision `4fbd22cd78421f05b1ecdb4fc5725bc7a7bd8f66`. The tracked report records SHA-256 hashes, class counts, removed rows and split provenance. A stratified, fixed-seed test subset of 600 texts was used for each comparable result. Classical pipelines fit on 12,000 training examples. The validation split determined calibration. The published RoBERTa model was developed on the TweetEval task. These metrics do not estimate accuracy for live-source data.

| Model | Accuracy | Macro F1 | Weighted F1 |
| --- | ---: | ---: | ---: |
| VADER | 0.518 | 0.517 | 0.525 |
| TF-IDF logistic regression | 0.565 | 0.561 | 0.566 |
| Multinomial Naive Bayes | 0.497 | 0.435 | 0.454 |
| Cardiff RoBERTa | 0.707 | 0.707 | 0.706 |
| BERT-tiny local fine-tune | 0.470 | 0.265 | 0.341 |

The BERT-tiny CPU run trained on 600 samples for two epochs and selected by validation loss. Negative recall was zero. It remains a research artifact. Logistic temperature scaling reduced held-out ECE from 0.114 to 0.085. MLflow logged dataset fingerprints, parameters, model artifacts where applicable, evaluation reports and run IDs. The MLflow health endpoint and experiment list responded successfully. [Sentiment evidence](sentiment.json) · [Fine-tuning evidence](fine-tune.json) · [Model cards](../../ml/model_cards/README.md)

## End-to-end verification

| Capability | Observed result |
| --- | --- |
| Kafka and Spark boundary | 12 authored events passed through raw Kafka and Spark into the existing validated topic. The independent AI worker published 108 predictions. |
| Recovery and idempotency | The second AI consumer pass wrote zero new records. Offline tests simulated failure after SQL staging and verified recovery with the same Parquet keys. |
| Warehouse and pgvector | Stored 12 vectors per 12-event run. Three filtered online searches each returned four expected records. Stream topic and PostgreSQL counts matched. Spark read 216 enriched Parquet records across the two verification namespaces. |
| Emotion, aspects and NER | Each task ran on all 12 events in the advanced demo. The pipeline emitted 95 successful task results and 13 review states. |
| Offline and review | The offline demo also stored 108 predictions. A human-review example wrote an independent correction and a retry wrote zero extra predictions. |
| Retrieval and topics | MiniLM, exact cosine and k-means were run on authored fixtures. Precision@4, recall@4 and MRR were all 1.0 across three defined queries. This is a fixture result. |
| Anomalies and forecasting | Z-score and Isolation Forest caught both injected anomalies. Isolation Forest raised five extra alerts. On the 23-observation rolling backtest, last-value MAE was 5.83 events and exponential-smoothing MAE was 6.85. Exponential smoothing had lower RMSE. |
| Drift | The controlled prediction shift triggered the label-distribution check. No concept-drift accuracy claim was made. |
| Optimization | The ONNX logistic head matched all 600 predicted labels. Its P95 batch time was slightly higher than scikit-learn for the measured run. |
| API and SQL | The local OpenAPI, sentiment and MLflow health checks returned HTTP 200. Invalid empty input returned 422. All 30 PostgreSQL analytics queries executed. Both analysis notebooks executed successfully against the measured artifacts. |
| Automated tests | 44 passed, 0 failed and 1 skipped in WSL with Spark, Kafka, PostgreSQL and pretrained checks enabled. The skip was MinIO. Windows offline checks reported 40 passed and five environment-gated skips. |

Evidence is available in the [streaming demonstration](stream-demo.json), [warehouse and vectors](kafka-warehouse.json), [offline experiment](offline-demo.json), [API smoke test](api-verification.json), [SQL execution](sql-verification.json), [drift results](drift.json) and [intelligence charts](intelligence.png).

## Performance

The pre-champion lightweight run processed 10,000 synthetic events at 31.71 events/s including SQLite and Parquet. The 1,000-event lightweight run with the champion processed 37.10 events/s. The 100-event advanced CPU run processed 3.63 events/s with 175.35 ms P95 inference and zero failed tasks. See the [benchmark report](BENCHMARK.md) for cold startup, memory, batch sizes and storage timing.

## Known limits and next verification

- Docker Compose and MinIO-backed storage remain unverified. With Docker available, build the AI overlay, run `ai migrate --vector`, start the AI worker and run the streaming demo before relying on the container path.
- The optional multilingual XLM-R route was configured but not downloaded and evaluated. Install the optional tokenizer stack, run `ai download multilingual`, then evaluate separately labelled Hindi, Spanish and French examples. The English model scores do not cover those languages.
- The advanced demo verified GoEmotions and NER inference without a local labelled evaluation. Add approved held-out corpora and report precision and recall before making multilingual, emotion or entity quality claims.
- Exact search was sufficient on the small verified corpus. Evaluate larger labels before adding HNSW or lexical hybrid ranking. K-means provides a measured low-cost topic baseline. BERTopic, UMAP and HDBSCAN remain optional experiments.
- ONNX exports the numeric head. Int8 quantization and full graph optimization remain open. Forecasts and anomaly accuracy are synthetic. No live Reddit content was used.
- Model load failure can produce an explicit unavailable status. The registry and review history require deliberate promotion. Streaming output can be redelivered across acknowledgement boundaries, and downstream consumers deduplicate by prediction ID.

## Reproduction and Phase 4

Key commands executed included `ai doctor`, `ai train sentiment --download`, `ai evaluate sentiment`, `ai train tiny --train-size 600 --epochs 2`, `ai optimize`, `ai migrate --vector`, `ai stream start`, `ai benchmark`, and the offline, streaming, SQL and figure scripts. See the [Phase 3 operating guide](../../docs/phases/phase-3.md) for install and download commands, MLflow startup, the loopback inference API and shutdown. See the [architecture](../../docs/architecture/ai-architecture.md) for the schema, outbox, model and retrieval decisions.

Practice explaining how split-aware deduplication affects reported quality, why logistic calibration uses validation data, and why stable prediction IDs are still necessary with Kafka acknowledgements. The [study guide](../../docs/learning/phase-3-study-guide.md), [math guide](../../docs/learning/phase-3-mathematics.md), and [interview guide](../../docs/learning/phase-3-interview-preparation.md) cover those topics. The [Phase 4 handoff](../../docs/phases/phase-4-handoff.md) provides the evidence retrieval boundary and recommended orchestration and reliability work.

## Résumé bullets grounded in verification

- Trained and calibrated a three-class TF-IDF sentiment classifier using deduplicated TweetEval splits and MLflow experiment tracking.
- Benchmarked four sentiment baselines on the same 600 held-out examples and ran a genuine two-epoch CPU transformer fine-tune.
- Built an independent Kafka consumer that produced 108 versioned task predictions from 12 validated events and verified duplicate-safe replay.
- Integrated MiniLM embeddings with PostgreSQL pgvector and tested exact cosine retrieval with topic filters and explicit relevance judgments.
- Built a typed FastAPI model lab, a low-confidence review queue and a separate correction history.
- Measured outlier detection, rolling-origin forecasts, controlled drift and ONNX numerical agreement with reproducible, versioned evidence.
