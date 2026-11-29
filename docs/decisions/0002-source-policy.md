# ADR 0002 source selection and fixture data

**Decision.** Connect to approved public interfaces and provide an offline simulator with reproducible identifiers and fixture faults. Keep Reddit optional. Match configurable keywords over validated title and content and retain only selected source fields.

**Alternatives.** Web scraping introduces source-specific fragility and access requirements. Using live sources for automated verification would make tests dependent on network access and changing data.

**Trade-offs.** A polling window limits completeness, and literal keywords miss context and synonyms. Synthetic labels test the ingestion path and have no predictive meaning.
