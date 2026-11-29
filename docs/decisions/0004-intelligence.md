# ADR 0004 independent intelligence and reproducible models

- Consume the validated log in a new worker. A model startup failure should not interrupt the Phase 2 Spark query.
- Use TweetEval with split-aware exact deduplication. Fitting TF-IDF on all rows would leak feature information into validation and test.
- Use a compact validated dataset subset and CPU BERT-tiny experiment. RoBERTa, emotion, embeddings and entity models are versioned independent deployable stages.
- Keep output storage separate and use durable SQL staging. A broker consumer retries safely within the prediction warehouse, while output acknowledgements and input commits span different systems.
- Use exact cosine over normalized, revision-specific vectors. Benchmark approximate retrieval only when a labelled dataset and scale justify it.
- Let humans append corrections and gate promotion on training-fold performance and a matching corpus. Keep benchmark test outcomes separate from candidate selection.
- Use minimum cohort sizes and labelled validation evidence before interpreting drift. Keep future RAG and public dashboards outside Phase 3.
