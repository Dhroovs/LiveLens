FROM python:3.13.14-slim-bookworm
WORKDIR /app
ARG WITH_TRANSFORMERS=0
COPY requirements-lock.txt requirements-phase2.txt requirements-phase3.txt requirements-phase3-transformers.txt pyproject.toml ./
COPY src src
RUN python -m pip install --no-cache-dir -r requirements-phase3.txt \
    && if [ "$WITH_TRANSFORMERS" = "1" ]; then \
    python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.8.0+cpu \
    && python -m pip install --no-cache-dir -r requirements-phase3-transformers.txt; fi \
    && python -m pip install --no-deps .
COPY configs configs
COPY migrations migrations
COPY sql sql
