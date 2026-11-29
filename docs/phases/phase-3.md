# Phase 3 AI intelligence and MLOps

Phase 3 consumes Phase 2's validated Kafka events through an independent worker. It can also enrich a bounded archive on a laptop without Kafka, PostgreSQL or external API access. Install or download the selected artifacts once before working offline.

| Component | File | Behavior |
| --- | --- | --- |
| Corpus | `ai/training.py` | Pinned TweetEval input, disjoint official splits after exact deduplication, fingerprints, class counts and download controls |
| Training | `ai/training.py`, `ai/experiments.py` | VADER, TF-IDF logistic and Naive Bayes, Cardiff RoBERTa, BERT-tiny fine-tuning and MLflow tracking |
| Intelligence | `ai/inference.py`, `ai/models.py` | Versioned sentiment, GoEmotions, domain-aspect baseline, NER, language, keywords and normalized MiniLM vectors |
| Enrichment | `ai/pipeline.py`, `ai/store.py` | Kafka offset ownership, durable staged predictions, idempotent warehouse writes, enriched Parquet and acknowledged publication |
| Analytics | `ai/analytics.py`, `sql/ai/analytics.sql` | Normalized-vector clustering, descriptive SQL, Z-score and Isolation Forest, rolling-origin forecasts and drift |
| Serving | `ai/api.py`, `ai/commands.py` | Loopback inference lab and OpenAPI, explicit model selection, semantic search and review |

## Install on the existing Phase 2 foundation

Run commands from the repository root. WSL or Linux is preferred for the streaming and CPU-model runtime on hosts whose Windows Application Control blocks Kafka's native client. Use the active project Python or the full path to the virtual environment executable. Both Bash and PowerShell use these Python arguments.

```text
python -m pip install -r requirements-phase3.txt
python -m pip install --no-deps -e .
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0+cpu
python -m pip install -r requirements-phase3-transformers.txt
python -m livelens.cli ai doctor
python -m livelens.cli ai download sentiment emotion embedding ner tiny
python -m livelens.cli ai train sentiment --download
python -m livelens.cli ai evaluate sentiment
python -m livelens.cli ai train tiny --train-size 600 --epochs 2
python scripts/phase3_demo.py
```

The lightweight profile needs only the first two install commands. Downloading datasets and weights is explicit. WSL verification used roughly 1.5 GiB of model weights across the pinned English components. Additional disk is needed for PyTorch, Spark and the package cache. Advanced inference needs enough memory to keep several models loaded. For GPU evaluation, install the appropriate PyTorch wheel and set `LIVELENS_AI_DEVICE=cuda` after confirming device support. CPU is the verified default.

PowerShell sets a profile with `$env:LIVELENS_AI_PROFILE = "advanced"`. Bash uses `export LIVELENS_AI_PROFILE=advanced`. Lightweight uses VADER, the local logistic champion if available, language, aspects and keywords. Balanced adds RoBERTa and embeddings. Advanced and research add emotions and NER. The English classifiers flag uncertain language. The optional XLM-R route requires its separate explicit download and SentencePiece dependency.

## Data and models

TweetEval classes are negative, neutral and positive. The test set has priority in deduplication, followed by validation and training. Grid search fits TF-IDF within training folds. Validation determines temperature. The experiment selected 600 held-out texts with a fixed stratified seed and used that same subset across all four comparable evaluations and the compact fine-tune. The published RoBERTa checkpoint was trained on the TweetEval benchmark. External pretraining overlap beyond documented splits is unknown. Results do not establish accuracy on LiveLens public sources.

VADER preserves punctuation and negation and uses thresholds of ±0.05. Its component scores are heuristic. Logistic regression uses calibrated probabilities and exposes signed per-feature logit contributions. RoBERTa uses three softmax scores without local calibration. GoEmotions uses independent sigmoid scores, emits supported upstream labels at threshold 0.4, and is not evaluated here against a labelled emotion corpus. NER excludes people from persisted predictions. Aspect labels reflect explicit mentions in clause context. Language scores are detector outputs and short text can be marked `und`.

## Streaming and vector retrieval

With Kafka, Spark and PostgreSQL available, initialize the AI topics and optional vector schema, then run the independent worker.

```text
python -m livelens.cli ai migrate --vector
python -m livelens.cli ai stream init
python -m livelens.cli ai stream start --limit 100 --seconds 180
python -m livelens.cli ai stream status
python -m livelens.cli ai search --query "electric vehicle charging problems" --topic charging --postgres
python scripts/phase3_sql.py
python scripts/phase3_stream_demo.py
```

The separate Alembic history keeps Phase 2 migrations independent. The vector schema uses exact cosine distance and one model revision per query. Source, topic and date filters are applied before returning IDs and similarity scores. HNSW and hybrid ranking need larger relevance judgments before deployment. SQLite and PyArrow provide the offline analogue. Enriched Parquet is a separate output under `data/ai/enriched/schema=1.0/date=…`.

Use `docker compose -f docker-compose.yml -f docker-compose.ai.yml --profile streaming --profile ai up -d --build kafka postgres spark ai-worker` for the optional container profile. The override extends the existing PostgreSQL image at the same server major and preserves its volume. Set `LIVELENS_AI_WITH_TRANSFORMERS=1` and prepopulate `data/ai` before advanced startup. Docker execution was unavailable in development verification. Stop with the same Compose files and `stop ai-worker spark kafka postgres`.

## Review, monitoring and experiments

```text
python -m livelens.cli ai enrich --path data/bronze --limit 1000
python -m livelens.cli ai feedback list
python -m livelens.cli ai feedback add --prediction-id ID --label neutral
python -m livelens.cli ai topics discover
python -m livelens.cli ai similarity --threshold 0.85
python -m livelens.cli ai anomalies detect
python -m livelens.cli ai forecast
python -m livelens.cli ai benchmark --sizes 100 1000 10000
python -m livelens.cli ai serve --port 8010
mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///data/ai/tracking.sqlite
```

Open API documentation at `http://127.0.0.1:8010/docs` and MLflow at `http://127.0.0.1:5000` from the environment used to train. An alternate MLflow URI can be supplied via `LIVELENS_MLFLOW_URI`. Local registry artifacts use hash-addressed skops files and a champion pointer. Promotions require matching dataset fingerprints and no reduction in cross-validation macro F1. The explicit rollback switch restores a previously verified artifact. Feedback adds an independent correction and never triggers automatic training.

Use `ai drift report --reference reference.json --current current.json` on compatible prediction cohorts. These checks can identify distribution shifts. Accuracy or concept drift requires fresh matched labels.

[Architecture](../architecture/ai-architecture.md) · [Responsible AI](../architecture/responsible-ai.md) · [Completion report](../../reports/phase3/COMPLETION_REPORT.md)
