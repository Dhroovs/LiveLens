FROM python:3.13.14-slim-bookworm AS app
WORKDIR /app
ARG WITH_TRANSFORMERS=0
COPY requirements-lock.txt requirements-phase2.txt requirements-phase3.txt requirements-phase4.txt requirements-phase3-transformers.txt pyproject.toml ./
COPY src src
RUN python -m pip install --no-cache-dir -r requirements-phase4.txt \
    && if [ "$WITH_TRANSFORMERS" = "1" ]; then \
        python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.8.0+cpu \
        && python -m pip install --no-cache-dir -r requirements-phase3-transformers.txt; fi \
    && python -m pip install --no-deps .
COPY configs configs

FROM app AS workflows
COPY requirements-phase4-warehouse.txt ./
RUN python -m venv /opt/airflow \
    && /opt/airflow/bin/pip install --no-cache-dir 'apache-airflow==3.1.3' \
        --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.1.3/constraints-3.13.txt \
    && python -m venv /opt/dbt \
    && /opt/dbt/bin/pip install --no-cache-dir -r requirements-phase4-warehouse.txt
COPY orchestration orchestration
COPY warehouse warehouse
