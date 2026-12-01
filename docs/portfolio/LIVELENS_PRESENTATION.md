# LiveLens portfolio presentation

## 1. LiveLens

Social intelligence from archived events to cited answers.

**Speaker notes.** Open the landing page, then enter as a guest.

## 2. The problem

Public conversations arrive quickly and across different sources. Analysts need consistent event records and traceable outputs.

**Speaker notes.** Give an example of duplicate ingestion and explain why it distorts a dashboard count.

## 3. System architecture

```mermaid
flowchart LR
    Sources --> Python[Python validation]
    Python --> Bronze
    Python --> Kafka
    Kafka --> Spark
    Spark --> Silver
    Silver --> Gold[dbt Gold]
    Silver --> AI[Versioned model predictions]
    Bronze --> Evidence[Evidence index]
    Evidence --> API[FastAPI]
    Gold --> API
    API --> React
```

**Speaker notes.** Walk from left to right. Explain where retries create observable boundaries.

## 4. Ingestion and replay

Bronze preserves validated records. The Kafka outbox keeps pending deliveries available after an interruption.

**Speaker notes.** Introduce event ID, acknowledgement, partition and checkpoint in that order.

## 5. Streaming and the warehouse

Spark produces Silver facts. PostgreSQL receipts track batch completion. dbt publishes three Gold views.

**Speaker notes.** Explain why counting topic memberships and counting source events can produce different totals.

## 6. Model evaluation

RoBERTa 0.707, logistic regression 0.561 and VADER 0.517 held-out macro F1.

**Speaker notes.** Explain macro F1 as an average over classes, and distinguish the evaluated models from the VADER classifier shown on the dashboard.

## 7. The intelligence workspace

![Verified desktop overview](../../reports/phase5/overview.png)

**Speaker notes.** Show the snapshot label, event volume, topic rankings and sentiment mix. Click a topic and open the event feed.

## 8. Search and citations

Lexical and vector retrieval rank archived evidence. Lens AI links its response to the returned chunks.

**Speaker notes.** Run a solar query. Open a citation and explain what citation ID validation checks.

## 9. Orchestration and monitoring

Airflow recovered from a missing input. Great Expectations detected an injected duplicate. Prometheus and Grafana agreed on 17 observed requests.

**Speaker notes.** Describe the failure injection and distinguish a scrape outage from an empty data window.

## 10. Demonstration and deployment

The engineering edition runs on loopback. The public build contains synthetic data and a recorded CPU answer.

**Speaker notes.** Explain the memory and operational cost of Kafka, Spark, Airflow and model inference. Close with the tested model limit of two correct answers on four synthetic questions.

## 11. What I learned

Stable data contracts, replay semantics, model evaluation, traceable AI, and honest deployment boundaries.

**Speaker notes.** Pick a code path you can explain from input through error handling. Mention where AI assistance was used.
