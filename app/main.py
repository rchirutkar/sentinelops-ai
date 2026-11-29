from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InvestigateRequest(ClosedModel):
    incident_id: str = Field(
        pattern=r"^INC-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$",
        max_length=64,
    )


def create_app() -> FastAPI:
    mcp_url = os.environ.get(
        "SENTINELOPS_MCP_URL",
        "http://sentinelops-mcp:8000/mcp",
    )
    caller_id = os.environ.get(
        "SENTINELOPS_MCP_CALLER_ID",
        "sentinelops-app",
    )

    app = FastAPI(title="SentinelOps Application", docs_url=None, redoc_url=None)

    async def call_mcp(tool_name: str, arguments: dict) -> dict:
        headers = {
            "X-SentinelOps-Caller-ID": caller_id,
            "X-SentinelOps-Role": "reader",
        }
        async with streamablehttp_client(mcp_url, headers=headers) as (
            read_stream,
            write_stream,
            _,
        ):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
                if result.isError:
                    raise RuntimeError("MCP tool failed")
                for item in result.content:
                    text = getattr(item, "text", None)
                    if text:
                        parsed = json.loads(text)
                        if isinstance(parsed, dict):
                            return parsed
                structured = getattr(result, "structuredContent", None)
                if isinstance(structured, dict):
                    return structured
                raise RuntimeError("MCP returned no structured result")

    @app.get("/health")
    def health() -> dict:
        return {"service": "sentinelops-app", "status": "ok"}

    @app.post("/investigate")
    def investigate(request: InvestigateRequest) -> dict:
        try:
            incident = asyncio.run(
                call_mcp(
                    "get_incident_details",
                    {
                        "incident_id": request.incident_id,
                        "correlation_id": "COR-APP-INVESTIGATION",
                    },
                )
            )
            logs = asyncio.run(
                call_mcp(
                    "read_application_logs",
                    {
                        "incident_id": request.incident_id,
                        "correlation_id": "COR-APP-INVESTIGATION",
                        "limit": 20,
                    },
                )
            )
            return {
                "status": "success",
                "incident": incident,
                "logs": logs,
                "remediation": "not_executed",
            }
        except Exception:
            raise HTTPException(
                status_code=503,
                detail={"status": "failure", "error_code": "mcp_investigation_failed"},
            ) from None

    return app


app = create_app()
