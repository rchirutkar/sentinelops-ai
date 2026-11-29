FROM python:3.12.16-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY mcp_servers/requirements.txt /tmp/requirements.txt
RUN python -m pip install --quiet --requirement /tmp/requirements.txt

FROM base AS test
COPY . /app
RUN python -m pip install --quiet pytest==9.2.0
USER 10001:10001
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "/app/tests/test_mcp_server.py"]

FROM base AS runtime
RUN useradd --uid 10001 --create-home sentinelops
RUN mkdir -p /data && chown 10001:10001 /data
COPY mcp_servers /app/mcp_servers
COPY rag /app/rag
COPY fixtures /app/fixtures
COPY runbooks /app/runbooks
USER 10001:10001
ENV SENTINELOPS_MCP_ROLE=reader
CMD ["python", "-m", "mcp_servers.server"]
