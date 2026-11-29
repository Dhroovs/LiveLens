# Phase 3 CPU benchmark

Measured in Ubuntu 24.04 under WSL on the Intel Core Ultra 9 185H Windows host with 22 logical CPUs. WSL reported 7,653 MiB RAM. The model process used Python 3.13.12, PyTorch 2.8.0 CPU and two model threads. CUDA was unavailable. Inference was measured with synthetic events, and persistence included SQLite staging and atomic Parquet publication. The shared development machine was not an isolated load-testing host.

| Profile | Events | Batch limit | Complete events/s | P50 inference (ms) | P95 inference (ms) | P99 inference (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lightweight before attaching the local champion | 100 | 32 | 20.29 | 9.22 | 30.21 | 52.34 |
| Lightweight before attaching the local champion | 1,000 | 32 | 38.98 | 3.32 | 9.96 | 15.22 |
| Lightweight before attaching the local champion | 10,000 | 32 | 31.71 | 2.46 | 6.14 | 8.61 |
| Lightweight with champion | 100 | 64 | 37.31 | 18.08 | 22.16 | 31.13 |
| Lightweight with champion | 1,000 | 64 | 37.10 | 15.91 | 21.36 | 25.12 |
| Advanced with champion and four pretrained models | 100 | 16 | 3.63 | 132.97 | 175.35 | 205.52 |

The advanced run wrote 900 predictions with zero failed stages and ended at 1,794,027,520 resident bytes, approximately 1.67 GiB. The first advanced event took 12.11 seconds because it initialized the lazy pretrained models. The 10,000-event lightweight run spent 287.43 of 315.39 seconds in persistence. Profile measurements include the pipeline runtime available at the time. They are separate from held-out model scoring and do not establish a Kafka throughput limit.

MiniLM produced 9.6, 203.1 and 347.9 embeddings/s on workloads of 1, 16 and 128 texts under the measured enqueue conditions. One 384-feature float32 vector takes 1,536 bytes before container overhead. Three authored retrieval queries returned every intended item in their top four. A 0.75 cosine threshold matched four of six manual paraphrase judgments and missed two genuine paraphrases. Use the evidence as a controlled behavior check.

The numeric ONNX head agreed with scikit-learn on all 600 labels. P95 batch time was 0.655 ms for ONNX and 0.610 ms for scikit-learn. The comparison excludes shared text vectorization, densification and calibration. The experiment supplies portability evidence and left the champion unchanged.

[Baseline runs](benchmark.json) · [Champion runs](benchmark-champion.json) · [Advanced run](benchmark-advanced.json) · [MiniLM measurements](embedding-performance.json) · [ONNX measurements](onnx.json)
