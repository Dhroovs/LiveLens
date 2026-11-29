# LiveLens project instructions

LiveLens is a portfolio project for social intelligence and data streaming. Read README.md, the current phase guide and the phase handoff before modifying architecture.

1. Data ingestion and engineering foundation
2. Kafka and PySpark streaming
3. AI, ML, NLP and MLOps
4. Orchestration, quality, observability and generative AI
5. Dashboard, cloud deployment, testing and documentation

Implement the authorized phase only. Keep the Python modules typed at their main boundaries and use clear names, bounded retries and isolated source failures. Keep Bash and PowerShell command differences explicit. Use the pinned dependencies on the documented Python version. Run Ruff lint, Ruff formatting checks and pytest. Keep offline tests deterministic and live verification opt-in. Report actual test and benchmark outcomes.

Use approved public APIs, minimize source payloads, keep credentials in environment variables and leave generated live data outside Git. Bind development infrastructure to localhost. Obtain authorization for paid or cloud usage and remote pushes. Document semantics, trade-offs, failure modes and how to run each feature.

Phase 2 keeps the Phase 1 Bronze archive and adds a Kafka acknowledgement boundary. Read docs/phases/phase-2.md and docs/phases/phase-3-handoff.md before modifying streaming. Keep Kafka namespace, Spark checkpoint identity and PostgreSQL receipts aligned. Use the Phase 2 dependency lock for all-streaming tests. Keep optional infrastructure tests isolated and preserve state and volumes across shutdown.

Phase 3 consumes Phase 2 validated events through an independent worker. Read docs/phases/phase-3.md, docs/architecture/responsible-ai.md and docs/phases/phase-4-handoff.md before changing intelligence or retrieval. Keep the AI Alembic history separate. Preserve prediction IDs, upstream model revision, artifact hashes and training split provenance. Never commit corpus text, model weights or generated live data. Use the Phase 3 dependency lock for AI tests and run pretrained tests only against explicitly cached artifacts.

Follow docs/design-system.md in Phase 5. Inspect the actual GSAP and Apple design skill references before designing the frontend, and account for accessibility, performance and reduced motion.

Phase 4 evidence snapshots and reports are content addressed. Read docs/phases/phase-4.md, docs/architecture/genai-architecture.md and docs/phases/phase-5-handoff.md before changing these contracts. Keep generation providers local unless separately authorized. Validate all returned citation IDs and keep evidence text out of operational signals. Use requirements-phase4.txt for offline verification and separate environments for Airflow and dbt.
