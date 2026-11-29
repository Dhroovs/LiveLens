# Responsible AI and source handling

Use LiveLens for aggregate exploration and model engineering practice. Sentiment, entity matches and textual emotions are model outputs. They cannot establish an individual's emotional state or be used for consequential decisions or individual psychological profiling.

Training uses the pinned TweetEval benchmark and its documented constraints. The repository retains hashes and aggregate results. Underlying posts may carry original platform rights and publisher restrictions. Live content is kept in ignored project data and source-specific Phase 1 retention applies across Bronze, Silver, PostgreSQL, enrichment and review. Avoid collecting author names and direct identifiers. Person entities are filtered before persistence. Human correction notes should contain the reason for a correction rather than extra personal information.

Hugging Face revisions are pinned and fetched only on request. Inference loads local files with remote code disabled. Models use safetensors where published. The pinned older PyTorch archives use a trusted source and the Transformers restricted weight loader with PyTorch 2.8. Local scikit artifacts are loaded with skops after SHA-256 verification and the safe-type check. Treat model and runtime directories as local trusted storage. Run the API on loopback and keep model artifacts outside Git.

The English benchmark does not estimate performance on observed social populations. Language detection and social sentiment are unreliable on short, ambiguous or code-mixed posts. Review remains a separate label state. Monitor shifts against compatible cohorts and use labelled outcomes to investigate error rates. Consult source-specific allowed-use terms before applying models to live content.
