# Phase 3 study guide

Module basenames refer to `src/livelens/ai/`.

## Artificial intelligence

**Meaning.** A system producing outputs that normally require human judgement.

**Example.** Classify the tone of a product review.

**Why it matters.** Defines the boundaries of automated judgement.

**LiveLens implementation and technical details.** LiveLens reports uncertainty and named task models. See inference.py.

**Interview question.** Why separate tasks?

Each model has its own labels, evidence and failures.

## Machine learning

**Meaning.** Estimating rules from data.

**Example.** Learn the characteristics of spam from examples.

**Why it matters.** Models can generalize patterns beyond hand-written rules.

**LiveLens implementation and technical details.** The scikit pipelines learn vocabulary and classifier parameters only on training folds. See training.py.

**Interview question.** What makes a classifier learned?

Its behavior changes based on patterns in the training examples.

## Deep learning

**Meaning.** Learning multiple layers of representations.

**Example.** Recognize sentiment when several words interact.

**Why it matters.** Context can change meaning beyond individual terms.

**LiveLens implementation and technical details.** RoBERTa uses stacked transformer encoders. See models.py.

**Interview question.** Why train a simpler baseline first?

It establishes cost and quality before adding new hardware and latency.

## Supervised learning

**Meaning.** Learning from inputs with known outcomes.

**Example.** Train on reviews already labelled positive or negative.

**Why it matters.** Measures generalization with held-out labels.

**LiveLens implementation and technical details.** TweetEval has three supplied sentiment labels. See training.py.

**Interview question.** What supervision does Phase 3 use?

Human-provided benchmark sentiment labels.

## Unsupervised learning

**Meaning.** Finding structure without labelled outcomes.

**Example.** Group subscription complaints.

**Why it matters.** Useful when labels are unavailable.

**LiveLens implementation and technical details.** K-means groups normalized vectors and reports silhouette. See analytics.py.

**Interview question.** Does a cluster ID have ground-truth accuracy?

No. It is an exploratory grouping that needs interpretation.

## Classification

**Meaning.** Choosing a category for an input.

**Example.** Assign a post to neutral, negative or positive.

**Why it matters.** Labels support aggregates and review.

**LiveLens implementation and technical details.** Three classes have a fixed index ordering. See training.py.

**Interview question.** How is classification different from forecasting?

Classification predicts categories, while the demonstrated forecast predicts numeric counts.

## Regression

**Meaning.** Predicting a numerical target.

**Example.** Estimate tomorrow's event count.

**Why it matters.** Supports numeric planning and can be evaluated with errors.

**LiveLens implementation and technical details.** The time-series workflow estimates a future nonnegative count. See analytics.py.

**Interview question.** Does logistic regression predict a numeric category?

It estimates class probabilities and uses them for classification.

## NLP

**Meaning.** Processing and modelling human language.

**Example.** Extract topic keywords from posts.

**Why it matters.** Text needs tokenization and careful handling of punctuation.

**LiveLens implementation and technical details.** Separate preprocessing preserves signals for each task. See text.py.

**Interview question.** Why is normalization model-specific?

Classical features and pretrained tokenizers rely on different input conventions.

## Tokenization

**Meaning.** Breaking text into model units.

**Example.** Split cloud security into words or subwords.

**Why it matters.** It determines context limits and features.

**LiveLens implementation and technical details.** Classical TF-IDF uses word n-grams, and pretrained models use their own tokenizer. See text.py and models.py.

**Interview question.** What is a subword?

A token can represent only part of a word, allowing uncommon words to be expressed.

## Stemming

**Meaning.** Removing suffixes heuristically.

**Example.** Reduce charging and charges to charg.

**Why it matters.** Can increase term overlap and create ambiguous stems.

**LiveLens implementation and technical details.** The verified sentiment configuration preserves the original forms. See text.py.

**Interview question.** Why leave stemming off?

A heuristic stem can remove useful differences and was not validated for this benchmark.

## Lemmatization

**Meaning.** Mapping a word to its dictionary form.

**Example.** Map was to be.

**Why it matters.** Helps compare forms for retrieval but may erase contextual cues.

**LiveLens implementation and technical details.** It is an optional research direction, without a production NLP stage. See text.py.

**Interview question.** What distinguishes a lemma from a stem?

A lemma is generally a valid dictionary form and can depend on context.

## TF-IDF

**Meaning.** Weight terms by frequency and scarcity.

**Example.** Emphasize charger relative to common words.

**Why it matters.** Creates sparse text features with useful weighting.

**LiveLens implementation and technical details.** Fit vectorizer inside each training fold. See training.py.

**Interview question.** Where does leakage occur?

Fitting the vectorizer with test data exposes test vocabulary and document frequencies.

## Bag of words

**Meaning.** Represent text by term frequencies.

**Example.** Represent a paragraph by counts of battery and camera.

**Why it matters.** It is a fast baseline with limited word order.

**LiveLens implementation and technical details.** Bigram features retain local pairs such as not good. See training.py.

**Interview question.** What order information remains?

Only the local order within configured n-grams.

## Logistic regression

**Meaning.** Linear logits mapped to class probabilities.

**Example.** Score negative terms and a positive intercept.

**Why it matters.** It is efficient and interpretable on sparse features.

**LiveLens implementation and technical details.** The multiclass model scores three classes with TF-IDF features. See training.py and inference.py.

**Interview question.** How do feature contributions work?

Each feature value times its class coefficient contributes to the logit.

## Naive Bayes

**Meaning.** Combine class priors and conditional feature likelihoods.

**Example.** Score spam based on words common in spam.

**Why it matters.** It provides a fast contrasting classical baseline.

**LiveLens implementation and technical details.** Multinomial Naive Bayes uses nonnegative TF-IDF and smoothing. See training.py.

**Interview question.** What is the naive assumption?

Features are treated as conditionally independent given the class.

## Support vector machines

**Meaning.** Separate classes using a maximum-margin boundary.

**Example.** Separate likely fraud cases in feature space.

**Why it matters.** The margin is useful, but it is not a probability.

**LiveLens implementation and technical details.** LiveLens uses Naive Bayes for this experiment and reserves SVM comparison. See training.py.

**Interview question.** How could you add probabilities?

Fit a calibration method on separate validation outputs.

## Neural networks

**Meaning.** Parameterized layers that transform inputs.

**Example.** Map tokens through hidden layers to logits.

**Why it matters.** Supports non-linear representations.

**LiveLens implementation and technical details.** The inference wrapper reuses pretrained parameters. See models.py.

**Interview question.** What is learned during fine-tuning?

The configured trainable weights and the task classification head.

## LSTM

**Meaning.** A gated recurrent network with memory.

**Example.** Track earlier words while reading a sentence.

**Why it matters.** It is an alternative to attention for sequences.

**LiveLens implementation and technical details.** The compact experiment uses BERT-tiny, without an LSTM comparison. See experiments.py.

**Interview question.** When might LSTMs help?

When sequence recurrence is useful and the cost trade-off is acceptable.

## Transformers

**Meaning.** Attention-based networks for sequence representations.

**Example.** Interpret the word battery next to disappointing.

**Why it matters.** Contextual text is useful for multi-task NLP.

**LiveLens implementation and technical details.** RoBERTa predicts sentiment and BERT extracts entity spans. See models.py.

**Interview question.** What constrains input length?

Tokenizer truncation and model context capacity.

## Attention

**Meaning.** Weight information from other positions.

**Example.** A token uses relevant nearby tokens.

**Why it matters.** It captures relationships across a sequence.

**LiveLens implementation and technical details.** Attention is internal to the pretrained model. See models.py.

**Interview question.** Does attention prove the reason for an answer?

No. It is one internal computation and does not establish causality.

## Self-attention

**Meaning.** Attention among positions in one input.

**Example.** Compare all words in a sentence to one another.

**Why it matters.** It supports context-dependent token representations.

**LiveLens implementation and technical details.** BERT-tiny computes attention in its encoder. See experiments.py.

**Interview question.** Why cap token length?

Standard attention time and memory increase roughly quadratically with sequence length.

## BERT

**Meaning.** A bidirectional transformer encoder family.

**Example.** Use preceding and following context to identify a location.

**Why it matters.** Encoders suit classification and token labeling.

**LiveLens implementation and technical details.** BERT NER runs as a pinned pretrained task model and BERT-tiny is trained locally. See models.py and experiments.py.

**Interview question.** What changes for NER?

The task head predicts token classes instead of one class for the entire text.

## RoBERTa

**Meaning.** A BERT-style encoder trained with revised pretraining choices.

**Example.** Transfer social-language features to sentiment.

**Why it matters.** Choice of pretraining domain matters.

**LiveLens implementation and technical details.** The Cardiff checkpoint was developed for tweet sentiment. See models.py.

**Interview question.** Why mention TweetEval training overlap?

The upstream model was trained on the benchmark and has documented domain exposure.

## DistilBERT

**Meaning.** A smaller BERT-style model produced by distillation.

**Example.** Train a compact student to mimic a larger teacher.

**Why it matters.** It can reduce inference cost.

**LiveLens implementation and technical details.** The smaller verified comparison uses BERT-tiny, a different model family. See experiments.py.

**Interview question.** Why compare DistilBERT separately?

It has a different architecture and training history.

## Transfer learning

**Meaning.** Adapt a pretrained representation to a new task.

**Example.** Reuse a text encoder for sentiment.

**Why it matters.** Reduces the amount of new labelled data required.

**LiveLens implementation and technical details.** BERT-tiny starts from pretrained weights and learns a new classification head. See experiments.py.

**Interview question.** Does transfer guarantee improvement?

No, domain mismatch and undersized training can limit performance.

## Fine-tuning

**Meaning.** Update pretrained weights on a task corpus.

**Example.** Train the compact encoder on labelled tweets.

**Why it matters.** It specializes learned representations.

**LiveLens implementation and technical details.** The CPU run optimizes both encoder and task head with a validation checkpoint. See experiments.py.

**Interview question.** How is the best checkpoint chosen?

By the minimum validation loss, before scoring the test subset.

## Loss functions

**Meaning.** Numerical objectives for model training.

**Example.** Penalize low probability assigned to the correct label.

**Why it matters.** Optimization needs a differentiable target.

**LiveLens implementation and technical details.** BERT uses multiclass cross-entropy. See experiments.py.

**Interview question.** Why record validation loss separately?

It can reveal deterioration even when training loss keeps improving.

## Optimizers

**Meaning.** Algorithms that update model weights using gradients.

**Example.** AdamW adjusts parameters after each mini-batch.

**Why it matters.** Affects convergence and stability.

**LiveLens implementation and technical details.** The compact training run uses AdamW and clips gradient norms. See experiments.py.

**Interview question.** What is weight decay?

A regularizing update that reduces parameter magnitude over time.

## Learning rate

**Meaning.** Scale of each optimizer update.

**Example.** Take smaller steps near a good solution.

**Why it matters.** Large values can destabilize training.

**LiveLens implementation and technical details.** Initial rate and exponential schedule are stored in the experiment. See experiments.py.

**Interview question.** Why log it per epoch?

It affects reproducibility and helps explain changes in loss.

## Epochs

**Meaning.** Passes through the training set.

**Example.** Read all training tweets twice.

**Why it matters.** More passes can help or overfit.

**LiveLens implementation and technical details.** The verified compact run uses a bounded epoch count. See experiments.py.

**Interview question.** When should training stop?

Use validation performance and resource bounds rather than unlimited passes.

## Batch size

**Meaning.** Number of inputs processed together.

**Example.** Predict 32 texts in one batch.

**Why it matters.** Controls memory and throughput.

**LiveLens implementation and technical details.** The worker limits events per poll and transformer evaluation batches tokens. See config.py and models.py.

**Interview question.** Why does warm inference differ from cold?

The first request may load model weights and initialize libraries.

## Overfitting

**Meaning.** Learning training quirks that do not generalize.

**Example.** Memorize repeated tweet phrasing.

**Why it matters.** Held-out quality can suffer.

**LiveLens implementation and technical details.** Training-only CV, disjoint text splits and regularization reduce risk. See training.py.

**Interview question.** What is a common warning signal?

Training quality improves while validation quality deteriorates.

## Underfitting

**Meaning.** Using a model too weak or too briefly trained.

**Example.** Classify many distinct emotions with one word rule.

**Why it matters.** Both training and validation results can be poor.

**LiveLens implementation and technical details.** A tiny dataset and low epoch budget constrain the fine-tuning result. See experiments.py.

**Interview question.** Can more compute alone fix underfitting?

Only if model capacity, features or optimization were the cause.

## Regularization

**Meaning.** Encourage simpler or smaller learned parameters.

**Example.** Use L2 to discourage extreme weights.

**Why it matters.** Improves generalization in some settings.

**LiveLens implementation and technical details.** The logistic search compares inverse regularization values C. See training.py.

**Interview question.** What does a larger C mean in logistic regression?

Less regularization under scikit-learn's convention.

## Class imbalance

**Meaning.** Different labels have different sample counts.

**Example.** Neutral may dominate a social benchmark.

**Why it matters.** Aggregate accuracy can hide weak minority performance.

**LiveLens implementation and technical details.** Split counts are logged and logistic regression uses balanced class weights. See training.py.

**Interview question.** Which metric gives minority classes equal importance?

Macro F1 averages the class F1 scores equally.

## Train validation and test splits

**Meaning.** Separate fitting, tuning and final scoring datasets.

**Example.** Practice questions versus a final exam.

**Why it matters.** Keeps evaluation independent of decisions.

**LiveLens implementation and technical details.** Official splits remain separate after deduplication. See training.py.

**Interview question.** Which split sets the calibration temperature?

Validation.

## Data leakage

**Meaning.** Information from evaluation influences training or model selection.

**Example.** Use answer-key vocabulary during training.

**Why it matters.** It inflates estimates of generalization.

**LiveLens implementation and technical details.** Exact normalized duplicates are removed between splits. See training.py.

**Interview question.** Can deduplication alone remove all leakage?

No. Paraphrases, upstream pretraining and shared timelines need other checks.

## Confusion matrix

**Meaning.** Counts of actual versus inferred classes.

**Example.** See how often neutral becomes negative.

**Why it matters.** It reveals which mistakes dominate.

**LiveLens implementation and technical details.** Rows are true labels and columns are predictions. See training.py and scripts/phase3_figures.py.

**Interview question.** What does the diagonal show?

Correct predictions for each class.

## Accuracy

**Meaning.** Correct predictions divided by all predictions.

**Example.** Score 80 of 100 reviews.

**Why it matters.** Easy to interpret but affected by class imbalance.

**LiveLens implementation and technical details.** The report includes accuracy on the same 600 examples. See training.py.

**Interview question.** Why compare accuracy and macro F1?

They emphasize different distributions of errors.

## Precision

**Meaning.** True positives divided by all predicted positives.

**Example.** Of flagged negative tweets, how many were negative?.

**Why it matters.** Useful when false positives cost time.

**LiveLens implementation and technical details.** Per-class precision appears in the classification report. See training.py.

**Interview question.** What happens when the model rarely predicts the class?

Precision may look high while recall is low.

## Recall

**Meaning.** True positives divided by all true positives and false negatives.

**Example.** Find how many negative examples were detected.

**Why it matters.** Measures coverage of a class.

**LiveLens implementation and technical details.** Recall is logged per class. See training.py.

**Interview question.** When prioritize recall?

When missing an important case is more costly than reviewing a false alarm.

## F1 score

**Meaning.** Harmonic mean of precision and recall.

**Example.** Balance both rates for negative sentiment.

**Why it matters.** Penalizes imbalanced precision and recall.

**LiveLens implementation and technical details.** Macro F1 scores the classical model search. See training.py.

**Interview question.** Why harmonic mean?

One very low component strongly lowers the combined score.

## Macro and weighted F1

**Meaning.** Equal-class averaging versus support-weighted averaging.

**Example.** Compare minority and majority class influence.

**Why it matters.** Clarifies what the score emphasizes.

**LiveLens implementation and technical details.** The same report records both metrics. See training.py.

**Interview question.** Which is driven more by common labels?

Weighted F1.

## Confidence calibration

**Meaning.** Align probabilities with observed correctness.

**Example.** Review whether predictions near 0.7 are right about 70 percent of the time.

**Why it matters.** Supports meaningful uncertainty thresholds.

**LiveLens implementation and technical details.** Optimize a temperature on validation NLL and inspect ECE and Brier on held-out data. See training.py.

**Interview question.** Does temperature scaling change the top label?

A positive global temperature changes probabilities while preserving their ordering.

## Sentiment analysis

**Meaning.** Estimate the tone of text.

**Example.** Label a complaint negative.

**Why it matters.** Useful for descriptive monitoring alongside source context.

**LiveLens implementation and technical details.** VADER, logistic and RoBERTa are separate predictions. See inference.py.

**Interview question.** Is a negative label factual evidence of dissatisfaction?

It is a text-model interpretation and may be wrong.

## Aspect-based sentiment

**Meaning.** Estimate tone toward particular mentioned aspects.

**Example.** Praise cameras while criticizing batteries.

**Why it matters.** Keeps conflicting signals visible.

**LiveLens implementation and technical details.** The baseline matches explicit terms in contrast-separated clauses. See text.py.

**Interview question.** How does the baseline fail?

It can miss implicit aspects or the target of sarcasm.

## Emotion recognition

**Meaning.** Estimate emotions expressed in text.

**Example.** Detect disappointment and sadness in a post.

**Why it matters.** Multi-label context may supplement tone.

**LiveLens implementation and technical details.** GoEmotions gets independent sigmoid scores and supports multiple labels. See models.py.

**Interview question.** Why avoid softmax for this model?

Emotion labels are not mutually exclusive.

## Named entity recognition

**Meaning.** Find spans that name entities.

**Example.** Identify Amazon and Singapore.

**Why it matters.** Supports entity-level exploration with lineage.

**LiveLens implementation and technical details.** The NER wrapper returns normalized-text offsets and excludes people. See models.py.

**Interview question.** Do these offsets refer to the upstream raw HTML?

They refer to normalized input text.

## Text embeddings

**Meaning.** Numeric vectors for semantic content.

**Example.** Put paraphrases of charger failure near each other.

**Why it matters.** Enable retrieval that tolerates different wording.

**LiveLens implementation and technical details.** MiniLM encodes normalized 384-dimensional vectors. See models.py.

**Interview question.** Why track embedding revision?

Incompatible model spaces make cross-revision similarity meaningless.

## Cosine similarity

**Meaning.** Compare vector angles using the normalized dot product.

**Example.** Rank cloud access queries against stored events.

**Why it matters.** Measures directional relatedness.

**LiveLens implementation and technical details.** Exact pgvector retrieval uses cosine distance and filters revisions. See store.py.

**Interview question.** Is a high score proof of duplicate facts?

No. It is a resemblance signal.

## Semantic search

**Meaning.** Retrieve content based on meaning.

**Example.** Find subscription cost complaints without matching every word.

**Why it matters.** Improves relevance when wording differs.

**LiveLens implementation and technical details.** Authored relevance judgments measure retrieval on three controlled queries. See store.py and fixtures.py.

**Interview question.** Does fixture precision establish production relevance?

No. It establishes behavior on a small defined corpus.

## Vector databases

**Meaning.** Store vectors and provide nearest-neighbor queries.

**Example.** Search related product reports.

**Why it matters.** Keeps indexing, metadata and filters together.

**LiveLens implementation and technical details.** The local PostgreSQL implementation has an exact vector table. See store.py.

**Interview question.** What is metadata filtering?

Select only compatible source, topic, date and model revision before ranking.

## pgvector

**Meaning.** PostgreSQL extension for vector types and distances.

**Example.** Store MiniLM vectors beside events and filter on topics.

**Why it matters.** Avoids a separate development database.

**LiveLens implementation and technical details.** The AI migration provisions vector(384) in an independent schema history. See store.py.

**Interview question.** What does <=> return?

Cosine distance, which LiveLens converts to similarity as one minus distance.

## HNSW

**Meaning.** Approximate nearest-neighbor graph.

**Example.** Navigate a graph instead of scanning every vector.

**Why it matters.** It can trade recall and memory for latency.

**LiveLens implementation and technical details.** Current exact search provides the ground truth for future comparison. See store.py.

**Interview question.** Why avoid an HNSW performance claim here?

The verified vector corpus is too small to establish a useful latency-recall trade-off.

## Clustering

**Meaning.** Group observations with similar features.

**Example.** Find theme groups in encoded posts.

**Why it matters.** Useful when labels are unavailable.

**LiveLens implementation and technical details.** K-means groups same-revision normalized embeddings. See analytics.py.

**Interview question.** Can cluster ordering be compared between runs?

Only after aligning clusters or versioning and interpreting their representatives.

## UMAP

**Meaning.** Reduce dimensionality while preserving local neighborhoods.

**Example.** Project embeddings into two dimensions for a plot.

**Why it matters.** Useful for visualization and clustering research.

**LiveLens implementation and technical details.** The current baseline clusters full-space embeddings. See analytics.py.

**Interview question.** Can a two-dimensional visualization rank production neighbors?

Primary retrieval should use the original validated vector space.

## HDBSCAN

**Meaning.** Cluster dense groups and mark some points as noise.

**Example.** Find themes with irregular group sizes.

**Why it matters.** Can recognize outliers without fixing k.

**LiveLens implementation and technical details.** Current k-means is simpler to bound and benchmark. See analytics.py.

**Interview question.** Why might HDBSCAN better handle outliers?

It can leave low-density examples unassigned.

## BERTopic

**Meaning.** Embedding clustering with topic keywords.

**Example.** Group social conversations and name them using representative terms.

**Why it matters.** Can discover unfamiliar themes.

**LiveLens implementation and technical details.** The lightweight alternative reports embedding cluster size and representatives without fitting inside Kafka. See analytics.py.

**Interview question.** What needs validation for topic modelling?

Interpretability, stability and human review of sample clusters.

## Anomaly detection

**Meaning.** Identify observations unlike a reference.

**Example.** Flag an unexpected traffic spike.

**Why it matters.** Helps prioritize investigation.

**LiveLens implementation and technical details.** Z-score and Isolation Forest detect controlled injected spikes. See analytics.py.

**Interview question.** Is an anomaly automatically an incident?

No. Verify evidence and source freshness before escalating.

## Isolation Forest

**Meaning.** Detect unusual points by how easily random splits isolate them.

**Example.** Isolate an unusually large hourly count.

**Why it matters.** Can apply with only baseline data.

**LiveLens implementation and technical details.** The model fits the first 48 synthetic observations. See analytics.py.

**Interview question.** Why fit on the reference period?

Future anomalies should not influence the normal baseline.

## Time-series forecasting

**Meaning.** Predict later values from earlier values.

**Example.** Forecast event volume per interval.

**Why it matters.** Prevents future information leaking into modeling.

**LiveLens implementation and technical details.** Rolling-origin errors compare last-value and exponential smoothing. See analytics.py.

**Interview question.** What does the residual band mean?

An empirical interval from recent absolute errors, with no formal coverage guarantee.

## Explainable AI

**Meaning.** Describe evidence contributing to model outputs.

**Example.** Show terms associated with a negative score.

**Why it matters.** Helps review patterns and catch spurious features.

**LiveLens implementation and technical details.** Expose signed product of coefficient and TF-IDF term. See inference.py.

**Interview question.** Is a contribution proof of cause?

No. It describes a numerical term within the fitted model.

## SHAP

**Meaning.** Attribute predictions using a game-theoretic contribution approach.

**Example.** Explain several interacting features.

**Why it matters.** Provides a shared framework for feature attribution.

**LiveLens implementation and technical details.** The transparent linear baseline uses direct exact logit contributions. See inference.py.

**Interview question.** What would SHAP add?

A baseline-relative attribution framework, with assumptions and compute costs.

## LIME

**Meaning.** Fit a simple explanation near one prediction.

**Example.** Perturb a text by removing words and fit a local model.

**Why it matters.** Can expose locally influential features.

**LiveLens implementation and technical details.** It is not required for the directly interpretable logistic baseline. See inference.py.

**Interview question.** Why can LIME vary across runs?

Sampling perturbations and weighting choices influence the local surrogate.

## Model inference

**Meaning.** Apply a fitted model to new data.

**Example.** Predict the sentiment of a validated event.

**Why it matters.** Needs reproducible version and latency tracking.

**LiveLens implementation and technical details.** Per-task outputs include model revision and processing duration. See inference.py.

**Interview question.** Why reuse loaded weights?

Repeated initialization adds latency and memory churn.

## Model serving

**Meaning.** Expose inference through a controlled interface.

**Example.** POST a text to the local model lab.

**Why it matters.** Must bound input and concurrency.

**LiveLens implementation and technical details.** FastAPI publishes typed OpenAPI schemas and binds locally through the CLI. See api.py.

**Interview question.** Does serving retrain models per request?

No. The model runtime is cached and reused.

## MLOps

**Meaning.** Operate models and their data lifecycle.

**Example.** Track training, deploy and monitor each revision.

**Why it matters.** Makes behavior auditable and reproducible.

**LiveLens implementation and technical details.** MLflow and the registry record experiments and artifact identity. See training.py and pipeline.py.

**Interview question.** What needs versioning besides code?

Dataset hashes, model weights, label definitions and feature setup.

## MLflow

**Meaning.** Track experiments, metrics and artifacts.

**Example.** Compare training with different settings.

**Why it matters.** Prevents misattributing measured outcomes.

**LiveLens implementation and technical details.** Persistent SQLite backend records VADER, classical and transformer results. See training.py.

**Interview question.** How do you find a run again?

Use its immutable MLflow run ID in the report.

## Model registry

**Meaning.** A catalog of deployable versioned artifacts.

**Example.** Locate the active logistic policy.

**Why it matters.** Supports explicit deployment and rollback.

**LiveLens implementation and technical details.** Hash-addressed skops bundles have manifests and a champion pointer. See models.py.

**Interview question.** Why verify the artifact hash before loading?

It detects corruption or mismatch between the recorded identity and the file.

## Champion and challenger

**Meaning.** An active model and a candidate being evaluated.

**Example.** Compare a new logistic configuration before switching.

**Why it matters.** Prevents automatic changes from noisy results.

**LiveLens implementation and technical details.** Promotion compares CV scores on the same fingerprint, and rollback is explicit. See commands.py.

**Interview question.** Why avoid promoting on final test scores?

Repeated selection would turn the test set into tuning data.

## Model versioning

**Meaning.** Assign immutable identities to parameters and artifacts.

**Example.** Tie old predictions to the exact model that produced them.

**Why it matters.** Supports reproducibility and audit.

**LiveLens implementation and technical details.** The warehouse records model identities separately from facts. See inference.py and store.py.

**Interview question.** Can a newer model overwrite a prior prediction?

It generates a separate prediction ID.

## Model drift

**Meaning.** A change in observed model output behavior.

**Example.** Review activity rises on a new topic mix.

**Why it matters.** May motivate investigation.

**LiveLens implementation and technical details.** Prediction label distributions and runtime measures are compared between cohorts. See analytics.py.

**Interview question.** Can an unlabeled alert prove degraded accuracy?

No. Accuracy claims require matched labels.

## Data drift

**Meaning.** A change in the input distribution.

**Example.** New languages become more common.

**Why it matters.** Models trained on older distributions may be less reliable.

**LiveLens implementation and technical details.** Categorical source and language distributions are compared by total variation. See analytics.py.

**Interview question.** Does every data shift require retraining?

No. Investigate relevance and eventual performance first.

## Concept drift

**Meaning.** A change in input-to-label relationships.

**Example.** A frequently used phrase takes on a new meaning.

**Why it matters.** Can invalidate a classifier even if features look similar.

**LiveLens implementation and technical details.** The project flags distribution shifts and defers concept claims without fresh labels. See analytics.py.

**Interview question.** What evidence is needed?

Recent independently labelled examples with suitable comparison.

## Human-in-the-loop learning

**Meaning.** Include human correction in the model lifecycle.

**Example.** Review low-confidence tone before adding a label.

**Why it matters.** Improves data quality and maintains accountability.

**LiveLens implementation and technical details.** Feedback is separate from immutable original predictions. See store.py.

**Interview question.** Can the newest correction silently retrain the champion?

No. It becomes an input to a separately reviewed training process.

## Active learning

**Meaning.** Select useful examples for labelling.

**Example.** Prioritize disagreements over easy neutral examples.

**Why it matters.** Reduces human labelling effort.

**LiveLens implementation and technical details.** The review queue provides building blocks for a future active-learning loop. See commands.py.

**Interview question.** What could bias uncertainty sampling?

The sampled labels may overrepresent difficult cases and underrepresent normal traffic.

## ONNX

**Meaning.** A portable graph format for model computation.

**Example.** Run the logistic scoring head in a different runtime.

**Why it matters.** Allows comparable inference benchmarks.

**LiveLens implementation and technical details.** Export float32 logits and softmax with identical features. See optimization.py.

**Interview question.** Does this export replace the whole text pipeline?

It exports the numeric head. TF-IDF and calibration remain separate.

## Quantization

**Meaning.** Use lower-precision values to reduce computation or size.

**Example.** Represent weights as integers.

**Why it matters.** May help deployments if quality holds.

**LiveLens implementation and technical details.** The verified export measures float32 head agreement before any quantized variant. See optimization.py.

**Interview question.** What evidence is required before deploying INT8?

Latency and size gains plus sufficiently close quality and output agreement.

## Batch inference

**Meaning.** Process several inputs together.

**Example.** Encode many forum posts in one pass.

**Why it matters.** Improves utilization while adding queue latency.

**LiveLens implementation and technical details.** The worker stages bounded event batches, and vector encoding accepts batches. See models.py and pipeline.py.

**Interview question.** How does batching affect tail latency?

A longer wait for batch formation can delay individual responses.

## Model monitoring

**Meaning.** Observe coverage, failure and latency after deployment.

**Example.** Detect a rising low-confidence review rate.

**Why it matters.** Highlights reliability issues and changing data.

**LiveLens implementation and technical details.** Kafka publishes measured counts and the drift CLI compares cohorts. See analytics.py and pipeline.py.

**Interview question.** How can you distinguish latency from model drift?

Measure runtime distributions separately from scores and validate with matched labels.

## RAG foundations

**Meaning.** Retrieve evidence before generating an answer.

**Example.** Look up charging complaints before explaining a trend.

**Why it matters.** Evidence improves traceability and citation.

**LiveLens implementation and technical details.** The retrieval contract supplies event IDs, sources, timestamps and similarities. See store.py and docs/phases/phase-4-handoff.md.

**Interview question.** Does Phase 3 generate an assistant answer?

It provides evidence retrieval for Phase 4.
