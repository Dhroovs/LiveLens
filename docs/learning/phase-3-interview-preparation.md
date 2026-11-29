# Phase 3 interview preparation

## 1. Why separate tasks?

Each model has its own labels, evidence and failures.

## 2. What makes a classifier learned?

Its behavior changes based on patterns in the training examples.

## 3. Why train a simpler baseline first?

It establishes cost and quality before adding new hardware and latency.

## 4. What supervision does Phase 3 use?

Human-provided benchmark sentiment labels.

## 5. Does a cluster ID have ground-truth accuracy?

No. It is an exploratory grouping that needs interpretation.

## 6. How is classification different from forecasting?

Classification predicts categories, while the demonstrated forecast predicts numeric counts.

## 7. Does logistic regression predict a numeric category?

It estimates class probabilities and uses them for classification.

## 8. Why is normalization model-specific?

Classical features and pretrained tokenizers rely on different input conventions.

## 9. What is a subword?

A token can represent only part of a word, allowing uncommon words to be expressed.

## 10. Why leave stemming off?

A heuristic stem can remove useful differences and was not validated for this benchmark.

## 11. What distinguishes a lemma from a stem?

A lemma is generally a valid dictionary form and can depend on context.

## 12. Where does leakage occur?

Fitting the vectorizer with test data exposes test vocabulary and document frequencies.

## 13. What order information remains?

Only the local order within configured n-grams.

## 14. How do feature contributions work?

Each feature value times its class coefficient contributes to the logit.

## 15. What is the naive assumption?

Features are treated as conditionally independent given the class.

## 16. How could you add probabilities?

Fit a calibration method on separate validation outputs.

## 17. What is learned during fine-tuning?

The configured trainable weights and the task classification head.

## 18. When might LSTMs help?

When sequence recurrence is useful and the cost trade-off is acceptable.

## 19. What constrains input length?

Tokenizer truncation and model context capacity.

## 20. Does attention prove the reason for an answer?

No. It is one internal computation and does not establish causality.

## 21. Why cap token length?

Standard attention time and memory increase roughly quadratically with sequence length.

## 22. What changes for NER?

The task head predicts token classes instead of one class for the entire text.

## 23. Why mention TweetEval training overlap?

The upstream model was trained on the benchmark and has documented domain exposure.

## 24. Why compare DistilBERT separately?

It has a different architecture and training history.

## 25. Does transfer guarantee improvement?

No, domain mismatch and undersized training can limit performance.

## 26. How is the best checkpoint chosen?

By the minimum validation loss, before scoring the test subset.

## 27. Why record validation loss separately?

It can reveal deterioration even when training loss keeps improving.

## 28. What is weight decay?

A regularizing update that reduces parameter magnitude over time.

## 29. Why log it per epoch?

It affects reproducibility and helps explain changes in loss.

## 30. When should training stop?

Use validation performance and resource bounds rather than unlimited passes.

## 31. Why does warm inference differ from cold?

The first request may load model weights and initialize libraries.

## 32. What is a common warning signal?

Training quality improves while validation quality deteriorates.

## 33. Can more compute alone fix underfitting?

Only if model capacity, features or optimization were the cause.

## 34. What does a larger C mean in logistic regression?

Less regularization under scikit-learn's convention.

## 35. Which metric gives minority classes equal importance?

Macro F1 averages the class F1 scores equally.

## 36. Which split sets the calibration temperature?

Validation.

## 37. Can deduplication alone remove all leakage?

No. Paraphrases, upstream pretraining and shared timelines need other checks.

## 38. What does the diagonal show?

Correct predictions for each class.

## 39. Why compare accuracy and macro F1?

They emphasize different distributions of errors.

## 40. What happens when the model rarely predicts the class?

Precision may look high while recall is low.

## 41. When prioritize recall?

When missing an important case is more costly than reviewing a false alarm.

## 42. Why harmonic mean?

One very low component strongly lowers the combined score.

## 43. Which is driven more by common labels?

Weighted F1.

## 44. Does temperature scaling change the top label?

A positive global temperature changes probabilities while preserving their ordering.

## 45. Is a negative label factual evidence of dissatisfaction?

It is a text-model interpretation and may be wrong.

## 46. How does the baseline fail?

It can miss implicit aspects or the target of sarcasm.

## 47. Why avoid softmax for this model?

Emotion labels are not mutually exclusive.

## 48. Do these offsets refer to the upstream raw HTML?

They refer to normalized input text.

## 49. Why track embedding revision?

Incompatible model spaces make cross-revision similarity meaningless.

## 50. Is a high score proof of duplicate facts?

No. It is a resemblance signal.

## 51. Does fixture precision establish production relevance?

No. It establishes behavior on a small defined corpus.

## 52. What is metadata filtering?

Select only compatible source, topic, date and model revision before ranking.

## 53. What does <=> return?

Cosine distance, which LiveLens converts to similarity as one minus distance.

## 54. Why avoid an HNSW performance claim here?

The verified vector corpus is too small to establish a useful latency-recall trade-off.

## 55. Can cluster ordering be compared between runs?

Only after aligning clusters or versioning and interpreting their representatives.

## 56. Can a two-dimensional visualization rank production neighbors?

Primary retrieval should use the original validated vector space.

## 57. Why might HDBSCAN better handle outliers?

It can leave low-density examples unassigned.

## 58. What needs validation for topic modelling?

Interpretability, stability and human review of sample clusters.

## 59. Is an anomaly automatically an incident?

No. Verify evidence and source freshness before escalating.

## 60. Why fit on the reference period?

Future anomalies should not influence the normal baseline.

## 61. What does the residual band mean?

An empirical interval from recent absolute errors, with no formal coverage guarantee.

## 62. Is a contribution proof of cause?

No. It describes a numerical term within the fitted model.

## 63. What would SHAP add?

A baseline-relative attribution framework, with assumptions and compute costs.

## 64. Why can LIME vary across runs?

Sampling perturbations and weighting choices influence the local surrogate.

## 65. Why reuse loaded weights?

Repeated initialization adds latency and memory churn.

## 66. Does serving retrain models per request?

No. The model runtime is cached and reused.

## 67. What needs versioning besides code?

Dataset hashes, model weights, label definitions and feature setup.

## 68. How do you find a run again?

Use its immutable MLflow run ID in the report.

## 69. Why verify the artifact hash before loading?

It detects corruption or mismatch between the recorded identity and the file.

## 70. Why avoid promoting on final test scores?

Repeated selection would turn the test set into tuning data.

## 71. Can a newer model overwrite a prior prediction?

It generates a separate prediction ID.

## 72. Can an unlabeled alert prove degraded accuracy?

No. Accuracy claims require matched labels.

## 73. Does every data shift require retraining?

No. Investigate relevance and eventual performance first.

## 74. What evidence is needed?

Recent independently labelled examples with suitable comparison.

## 75. Can the newest correction silently retrain the champion?

No. It becomes an input to a separately reviewed training process.

## 76. What could bias uncertainty sampling?

The sampled labels may overrepresent difficult cases and underrepresent normal traffic.

## 77. Does this export replace the whole text pipeline?

It exports the numeric head. TF-IDF and calibration remain separate.

## 78. What evidence is required before deploying INT8?

Latency and size gains plus sufficiently close quality and output agreement.

## 79. How does batching affect tail latency?

A longer wait for batch formation can delay individual responses.

## 80. How can you distinguish latency from model drift?

Measure runtime distributions separately from scores and validate with matched labels.

## 81. Does Phase 3 generate an assistant answer?

It provides evidence retrieval for Phase 4.

## 82. Where does a Phase 3 worker consume data?

The Phase 2 validated topic, or a bounded Bronze/Silver archive when operating offline.

## 83. Which system owns the Kafka input offsets?

The independent AI consumer group. The upstream Spark checkpoint remains separate.

## 84. What if the process stops after Kafka acknowledges output?

The SQL completion marker can still be pending. Recovery republishes the same prediction IDs.

## 85. What if PostgreSQL is unavailable during batch staging?

The worker cannot commit offsets. Resume the consumer group after restoring the database.

## 86. How does a failed model stage recover later?

Failure IDs are distinct from successful predictions, so the same event and version can later produce an output.

## 87. Why use a separate migration history for Phase 3?

Core Phase 2 can run on its existing database image and schema without requiring pgvector.

## 88. Why make inference independent of core Spark?

A missing or exhausted model runtime cannot block Phase 2 writes.

## 89. How do you keep searches in a compatible embedding space?

Filter candidates on the exact revision that produced the query vector.

## 90. What is the meaning of P95 inference latency?

About 95 percent of sampled inference calls completed at or below that duration under the measured workload.

## 91. How can a small benchmark overstate production throughput?

It can omit network, queueing, cold starts, I/O, concurrency and diverse input lengths.

## 92. Why preserve publication and inference timestamps separately?

Their difference includes source age and queue delay, while the recorded stage duration measures model processing.

## 93. How does a model return several emotions for one event?

Independent label scores qualify against an explicit threshold.

## 94. Why mark unsupported language explicitly?

English sentiment scores may have weaker meaning outside their evaluation domain.

## 95. What protects users when an entity name is a person?

Person detections are excluded from persisted NER outputs to reduce unnecessary collection.

## 96. Can the VADER positive fraction be interpreted as probability?

No. Its heuristic component scores and compound polarity are not calibrated probabilities.

## 97. Does an empty semantic result imply no public concern?

No. The index may be small, stale or filtered, or the embedding stage may not have completed.

## 98. How should a dashboard show a missing enrichment stage?

Use versioned stage availability and coverage, rather than silently substituting neutral scores.

## 99. Why report the RoBERTa benchmark provenance?

The upstream authors trained on TweetEval, so shared task exposure affects how broadly the measured score can be interpreted.

## 100. What distinguishes a retrieval label from a sentiment label?

A retrieval label says an event answers a query. Sentiment labels characterize its tone.

## 101. Why avoid committing corpus text and weights?

The repository can reproduce experiments with fingerprints and pinned sources while reducing storage and redistribution concerns.

## 102. How do duplicates differ from near-duplicates?

Exact events share stable identity. Near-duplicates share text or meaning and may still represent independent authors' opinions.

## 103. Why use deliberate synthetic shifts in a drift check?

They prove the alert logic responds to controlled changes without claiming live accuracy degradation.

## 104. When is a model ready to promote?

After compatible validation evidence, artifact verification, and an explicit operational decision.

## 105. What happens during review feedback?

An independent correction is appended, preserving the original prediction and its revision.

## 106. What does a scope-specific forecast show?

Expected counts for an observed history under a model. It does not predict population sentiment.

## 107. What evidence remains available for Phase 4?

Event references, model revision, source, times, query similarity, prediction confidence and observed health.

## 108. Which output is suitable for a Spark batch read?

The separate typed enriched Parquet dataset, joined on event ID where authorized.

## 109. What happens to malformed Kafka values?

The worker acknowledges a redacted diagnostic record to the AI DLQ before committing the input offset.

## 110. Why log both persistence seconds and model durations?

Database and file I/O can dominate total time even if inference is fast.
