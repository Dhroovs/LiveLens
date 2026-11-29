# 0005 Evidence snapshots and read-only analytics

Store versioned evidence in content-addressed files and update a single current pointer after validation. Keep search configuration independent from evidence identity. Use exact search on bounded corpora and reuse pinned MiniLM for the optional dense path.

Separate the database account that builds Gold from the application reader. Compile named intents into fixed statements with parameter binding. SQLite enables an independent query-only authorizer. PostgreSQL limits credentials to the two approved Gold views and enforces a three-second statement deadline.

Accept generic structured output from the loopback Ollama provider. For the small CPU model, constrain decoding to quoted evidence candidates. Evaluate answer relevance separately from citation validity. The main risks are irrelevant grounded quotes, snapshot size, primary-topic limits in portable analytics and in-memory session expiry.
