FROM eclipse-temurin:21.0.9_10-jre-noble AS java
FROM python:3.13.14-slim-bookworm
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH=/opt/java/openjdk/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-lock.txt requirements-phase2.txt pyproject.toml ./
COPY src src
RUN python -m pip install --no-cache-dir -r requirements-phase2.txt \
    && python -m pip install --no-deps .
COPY configs configs
COPY migrations migrations
COPY sql sql
CMD ["python", "-m", "livelens.cli", "stream", "start"]
