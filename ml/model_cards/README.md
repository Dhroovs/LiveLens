# Phase 3 model cards

Local evaluation is recorded in [sentiment results](../../reports/phase3/sentiment.json), [compact fine-tuning](../../reports/phase3/fine-tune.json), [semantic measurements](../../reports/phase3/embedding-performance.json) and [controlled analytics](../../reports/phase3/offline-demo.json). The sentiment comparison uses the same stratified held-out subset of 600 English TweetEval records. Reproduce installed runtimes and commands through the [Phase 3 guide](../../docs/phases/phase-3.md). Review the [source and intended-use constraints](../../docs/architecture/responsible-ai.md).

## VADER 3.3.2

Rule-based English sentiment baseline with heuristic positive, neutral and negative components and compound polarity. Text is capped by the worker, with punctuation and emoji retained. The model has no LiveLens training dataset. Its lexical rules can miss sarcasm, irony, technical context and code-mixed language. CPU-only deployment uses the MIT-licensed package. [Upstream VADER](https://github.com/cjhutto/vaderSentiment)

## TF-IDF logistic regression

LiveLens-trained model with hash-addressed weights and vocabulary. Uses TweetEval training and validation splits with a 12,000-record training subset and validation-fitted temperature. Reproduce via `ai train sentiment --download`. Inference is CPU-friendly and limited to the English routing policy, plus uncertain language flagged for review. Sparse features miss implicit sentiment and novel terms. Code dependencies use scikit-learn's BSD license, while underlying training text retains its own rights. [Dataset](https://github.com/cardiffnlp/tweeteval)

## Multinomial Naive Bayes

LiveLens-trained classical challenger with the same corpus and evaluation split. Its nonnegative term features and conditional-independence assumption can overcount correlated language. Validation calibration and held-out results accompany the artifact. Local CPU training and scoring use the same command as logistic regression. It is stored as a challenger and does not replace the champion.

## Cardiff RoBERTa latest

Pinned revision `3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7`. English social-text sentiment classifies negative, neutral and positive. The published checkpoint was fine-tuned on TweetEval. LiveLens caps tokenizer input at 128 tokens during scoring. Quality can decline on long posts, sarcasm and new domains. CPU works with more memory and latency than the classical baselines. License CC BY 4.0. [Upstream card](https://huggingface.co/cardiffnlp/twitter-roberta-base-sentiment-latest)

## LiveLens BERT-tiny experiment

A compact English pretrained BERT encoder with a new three-class sentiment head. The CPU run updates the encoder and head on 600 training examples and selects a validation checkpoint across two epochs. Test inputs are capped at 96 tokens. The observed negative recall was zero, so the model stays experimental. Reproduce with `ai train tiny --train-size 600 --epochs 2`. MIT base checkpoint. [Upstream BERT-tiny](https://huggingface.co/prajjwal1/bert-tiny)

## GoEmotions RoBERTa

Pinned revision `d75048347613a25d77de8cf6412eaae9fa7b26be`. English multi-label textual emotion classifier trained on GoEmotions. LiveLens applies sigmoid scores and a 0.4 display threshold. LiveLens verified extraction and supplied actual demo outputs. No local labelled emotion accuracy was established. Context, sarcasm and domain mismatch can lead to misleading emotion associations. Do not use it to infer psychological states. The checkpoint uses MIT terms. [Upstream model](https://huggingface.co/SamLowe/roberta-base-go_emotions)

## BERT NER

Pinned revision `d1a3e8f13f8c3566299d95fcfc9a8d2382a9affc`. Uses CoNLL-2003 entity training and emits supported tokens as normalized spans. Person entities are excluded from persisted results. Input is capped and offsets refer to the normalized text. Verification exercised organizations and locations. No local NER accuracy estimate was computed. MIT checkpoint. [Upstream model](https://huggingface.co/dslim/bert-base-NER)

## MiniLM embeddings

Pinned revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. English 384-dimensional text embeddings with L2 normalization. The model card documents pretraining, contrastive fine-tuning and truncation. LiveLens verified encoding, exact vector retrieval and three small authored relevance judgments. These results cannot establish retrieval quality in the wild. Apache 2.0. [Upstream model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

## Exploratory models and routing

K-means groups same-version embeddings without ground-truth topic labels. Isolation Forest is fit on the controlled reference segment and is evaluated on explicitly injected anomalies. Exponential smoothing and last-value methods are assessed with rolling-origin errors on the provided fixture. Their algorithm implementations come from scikit-learn and NumPy. None of these scores demonstrate production accuracy on external sources.

The optional multilingual XLM-R route is pinned and requires a separate cache and SentencePiece. Local language routing is verified. Multilingual model loading and multilingual accuracy are unverified. [Upstream multilingual model](https://huggingface.co/cardiffnlp/twitter-xlm-roberta-base-sentiment)
