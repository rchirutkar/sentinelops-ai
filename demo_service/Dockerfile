FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY demo_service/requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt

FROM base AS test
RUN python -m pip install --no-cache-dir httpx==0.29.0 pytest==9.2.0
COPY demo_service/__init__.py /app/demo_service/__init__.py
COPY demo_service/main.py /app/demo_service/main.py
COPY tests/test_demo_service.py /app/tests/test_demo_service.py
COPY fixtures /app/fixtures
COPY runbooks /app/runbooks
COPY rag /app/rag
COPY tests/test_synthetic_fixtures.py /app/tests/test_synthetic_fixtures.py
COPY tests/test_rag_pipeline.py /app/tests/test_rag_pipeline.py
CMD ["python", "-m", "pytest", "-q", "/app/tests"]

FROM base AS runtime
RUN groupadd --system --gid 10001 demo \
    && useradd --system --uid 10001 --gid demo --home-dir /nonexistent --shell /usr/sbin/nologin demo \
    && mkdir -p /data \
    && chown demo:demo /data
COPY --chown=10001:10001 demo_service/__init__.py /app/demo_service/__init__.py
COPY --chown=10001:10001 demo_service/main.py /app/demo_service/main.py
ENV DEMO_DB_PATH=/data/operations.sqlite3
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "demo_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
