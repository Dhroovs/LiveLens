FROM postgres:16.15-bookworm AS extensions
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates curl postgresql-server-dev-16
RUN curl -fSL https://github.com/pgvector/pgvector/archive/refs/tags/v0.6.0.tar.gz -o /tmp/vector.tgz \
    && tar -xf /tmp/vector.tgz -C /tmp \
    && make -C /tmp/pgvector-0.6.0 OPTFLAGS="" \
    && make -C /tmp/pgvector-0.6.0 install
FROM postgres:16.15-bookworm
COPY --from=extensions /usr/lib/postgresql/16/lib/vector.so /usr/lib/postgresql/16/lib/vector.so
COPY --from=extensions /usr/share/postgresql/16/extension/vector* /usr/share/postgresql/16/extension/
