FROM python:3.12.16-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY mcp_servers/requirements.txt /tmp/requirements.txt
RUN python -m pip install --quiet --requirement /tmp/requirements.txt
RUN useradd --system --uid 10001 --create-home sentinelops
COPY --chown=10001:10001 app /app/app
COPY --chown=10001:10001 agents /app/agents
COPY --chown=10001:10001 rag /app/rag
COPY --chown=10001:10001 runbooks /app/runbooks
COPY --chown=10001:10001 fixtures /app/fixtures
COPY --chown=10001:10001 mcp_servers /app/mcp_servers
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
