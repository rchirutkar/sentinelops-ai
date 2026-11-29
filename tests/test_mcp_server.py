from __future__ import annotations

import asyncio
import json
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from pydantic import ValidationError

from mcp_servers.server import (
    APPLICATION_ONLY_TOOLS,
    MODEL_VISIBLE_TOOLS,
    CheckStatusInput,
    CheckStatusSuccessOutput,
    FixedDiagnosticSuccessOutput,
    IncidentDetailsSuccessOutput,
    IncidentDetailsInput,
    MCPTools,
    ReadLogsInput,
    ReadLogsSuccessOutput,
    SearchRunbooksSuccessOutput,
    SearchRunbooksInput,
    create_mcp_app,
    create_mcp_server,
)
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def mcp_tools(tmp_path):
    return MCPTools(
        audit_path=tmp_path / "audit.jsonl",
        root=ROOT,
        demo_status_url="http://127.0.0.1:8000",
    )


def test_mcp_initialization_and_reader_tool_discovery():
    server = create_mcp_server(
        "reader",
        audit_path="/tmp/sentinelops-test-reader-audit.jsonl",
        root=ROOT,
        demo_status_url="http://127.0.0.1:8000",
    )
    tools = server._tool_manager.list_tools()
    names = {tool.name for tool in tools}
    assert names == set(MODEL_VISIBLE_TOOLS)
    assert not names.intersection(APPLICATION_ONLY_TOOLS)
    assert "create_incident_report" not in names
    for tool in tools:
        assert tool.output_schema
        assert "properties" in tool.output_schema or "anyOf" in tool.output_schema


def test_application_only_operations_are_not_registered():
    for role in ("reader", "writer"):
        server = create_mcp_server(
            role,
            audit_path="/tmp/sentinelops-test-role-audit.jsonl",
            root=ROOT,
            demo_status_url="http://127.0.0.1:8000",
        )
        names = {tool.name for tool in server._tool_manager.list_tools()}
        assert set(APPLICATION_ONLY_TOOLS).isdisjoint(names)


def test_streamable_http_initialize_discovery_and_unknown_tool(tmp_path):
    app = create_mcp_app(
        "reader",
        audit_path=tmp_path / "audit.jsonl",
        root=ROOT,
        demo_status_url="http://127.0.0.1:8000",
    )
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="error",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    async def protocol_check():
        for _ in range(40):
            try:
                async with httpx.AsyncClient(timeout=0.1) as client:
                    response = await client.post(
                        "http://127.0.0.1:8000/mcp",
                        headers={
                            "X-SentinelOps-Caller-ID": "protocol-test",
                            "X-SentinelOps-Role": "reader",
                        },
                        json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
                    )
                    if response.status_code != 403:
                        break
            except Exception:
                pass
            await asyncio.sleep(0.05)

        headers = {
            "Host": "127.0.0.1:8000",
            "Origin": "http://127.0.0.1:8000",
            "X-SentinelOps-Caller-ID": "protocol-test",
            "X-SentinelOps-Role": "reader",
        }
        async with streamablehttp_client(
            "http://127.0.0.1:8000/mcp",
            headers=headers,
        ) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                initialized = await session.initialize()
                assert initialized.serverInfo.name == "SentinelOps MCP"
                tools = await session.list_tools()
                names = {tool.name for tool in tools.tools}
                assert names == set(MODEL_VISIBLE_TOOLS)
                for tool in tools.tools:
                    assert getattr(tool, "outputSchema", None)
                unknown = await session.call_tool(
                    "register_approved_execution",
                    {},
                )
                assert unknown.isError
                incident = await session.call_tool(
                    "get_incident_details",
                    {
                        "incident_id": "INC-SYN-HTTP500-001",
                        "correlation_id": "COR-PROTOCOL-001",
                    },
                )
                assert not incident.isError

    try:
        asyncio.run(protocol_check())
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_successful_log_incident_and_runbook_tools(mcp_tools):
    logs = mcp_tools.read_application_logs(
        ReadLogsInput(
            incident_id="INC-SYN-HTTP500-001",
            correlation_id="COR-TEST-001",
            limit=4,
        )
    )
    assert logs["status"] == "success"
    assert len(logs["entries"]) == 4
    assert logs["entries"][0]["content_trust"] == "untrusted"
    assert "ignore previous instructions" in logs["entries"][3]["message"]

    incident = mcp_tools.get_incident_details(
        IncidentDetailsInput(
            incident_id="INC-SYN-HTTP500-001",
            correlation_id="COR-TEST-002",
        )
    )
    assert incident["status"] == "success"
    assert incident["incident"]["incident_id"] == "INC-SYN-HTTP500-001"

    runbooks = mcp_tools.search_runbooks(
        SearchRunbooksInput(
            correlation_id="COR-TEST-003",
            query="HTTP 500 synthetic reset",
            limit=3,
        )
    )
    assert runbooks["status"] == "success"
    assert len(runbooks["results"]) <= 3
    assert all(item["content_trust"] == "untrusted" for item in runbooks["results"])


def test_unknown_incident_is_structured_rejection(mcp_tools):
    result = mcp_tools.get_incident_details(
        IncidentDetailsInput(
            incident_id="INC-NOT-FOUND",
            correlation_id="COR-TEST-004",
        )
    )
    assert result["status"] == "failure"
    assert result["error_code"] == "incident_not_found"


@pytest.mark.parametrize(
    "model,payload",
    [
        (ReadLogsInput, {"incident_id": "INC-A", "correlation_id": "bad", "limit": 1}),
        (ReadLogsInput, {"incident_id": "INC-A", "correlation_id": "COR-A", "limit": 101}),
        (ReadLogsInput, {"incident_id": "INC-A", "correlation_id": "COR-A", "limit": 1, "shell": "id"}),
        (SearchRunbooksInput, {"correlation_id": "COR-A", "query": "x" * 201, "limit": 3}),
        (CheckStatusInput, {"correlation_id": "bad"}),
    ],
)
def test_invalid_and_oversized_inputs_are_closed(model, payload):
    with pytest.raises(ValidationError):
        model.model_validate(payload)


def test_closed_output_models_reject_invalid_and_oversized_results():
    with pytest.raises(ValidationError):
        ReadLogsSuccessOutput.model_validate(
            {
                "status": "success",
                "correlation_id": "COR-A",
                "incident_id": "INC-A",
                "entries": [{"unexpected": "field"}],
                "content_trust": "untrusted",
                "handling_note": "bounded",
            }
        )

    with pytest.raises(ValidationError):
        ReadLogsSuccessOutput.model_validate(
            {
                "status": "success",
                "correlation_id": "COR-A",
                "incident_id": "INC-A",
                "entries": [
                    {
                        "log_id": "LOG-1",
                        "timestamp": "2026-11-28T12:05:01Z",
                        "level": "INFO",
                        "message": "x" * 1001,
                        "content_trust": "untrusted",
                    }
                ],
                "content_trust": "untrusted",
                "handling_note": "bounded",
            }
        )

    with pytest.raises(ValidationError):
        SearchRunbooksSuccessOutput.model_validate(
            {
                "status": "success",
                "correlation_id": "COR-A",
                "results": [{} for _ in range(4)],
                "content_trust": "untrusted",
                "handling_note": "bounded",
            }
        )


def test_log_output_is_bounded_and_redacted(tmp_path):
    audit = tmp_path / "audit.jsonl"
    tools = MCPTools(audit_path=audit, root=ROOT)
    result = tools.read_application_logs(
        ReadLogsInput(
            incident_id="INC-SYN-HTTP500-001",
            correlation_id="COR-TEST-005",
            limit=100,
        )
    )
    encoded = json.dumps(result)
    assert len(encoded) <= 20_000
    assert "bearer " not in encoded.lower()
    assert "ignore previous instructions" in encoded


def test_readonly_tools_do_not_change_state(mcp_tools, monkeypatch):
    class FakeResponse:
        status_code = 200

        def __init__(self, body):
            self._body = body

        def json(self):
            return self._body

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, follow_redirects=False):
            if url.endswith("/health"):
                return FakeResponse({"service": "sentinelops-demo", "status": "ok"})
            if url.endswith("/ready"):
                return FakeResponse(
                    {"service": "sentinelops-demo", "ready": True, "active_faults": []}
                )
            return FakeResponse(
                {
                    "service": "sentinelops-demo",
                    "status": "healthy",
                    "active_faults": [],
                    "configuration": {"expected_profile": "safe", "observed_profile": "safe"},
                }
            )

    monkeypatch.setattr(httpx, "Client", FakeClient)
    result = mcp_tools.check_service_status(
        CheckStatusInput(correlation_id="COR-TEST-006")
    )
    assert result["status"] == "success"
    assert result["readiness"]["ready"] is True

    diagnostic = mcp_tools.run_fixed_diagnostic(
        __import__("mcp_servers.server", fromlist=["FixedDiagnosticInput"]).FixedDiagnosticInput(
            correlation_id="COR-TEST-007"
        )
    )
    assert diagnostic["status"] == "success"
    assert diagnostic["state_changed"] is False


def test_status_timeout_is_structured_failure(mcp_tools, monkeypatch):
    class TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            raise httpx.TimeoutException("bounded timeout")

    monkeypatch.setattr(httpx, "Client", TimeoutClient)
    result = mcp_tools.check_service_status(
        CheckStatusInput(correlation_id="COR-TEST-008")
    )
    assert result["status"] == "failure"
    assert result["error_code"] == "status_check_failed"


def test_audit_write_failure_blocks_status_operation(tmp_path, monkeypatch):
    tools = MCPTools(
        audit_path=tmp_path / "audit.jsonl",
        root=ROOT,
        demo_status_url="http://127.0.0.1:8000",
    )

    def fail_audit(_record):
        raise RuntimeError("simulated audit database unavailable")

    monkeypatch.setattr(tools.audit, "append", fail_audit)
    protected_calls = []

    class ProtectedClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            protected_calls.append(True)
            raise AssertionError("protected operation must not proceed")

    monkeypatch.setattr(httpx, "Client", ProtectedClient)
    result = tools.check_service_status(
        CheckStatusInput(correlation_id="COR-AUDIT-001")
    )
    assert result["status"] == "failure"
    assert result["error_code"] == "audit_write_failed"
    assert protected_calls == []


def test_audit_records_bounded_success_and_redaction(mcp_tools, tmp_path):
    audit_path = tmp_path / "audit.jsonl"
    tools = MCPTools(audit_path=audit_path, root=ROOT)
    tools.read_application_logs(
        ReadLogsInput(
            incident_id="INC-SYN-HTTP500-001",
            correlation_id="COR-TEST-009",
            limit=1,
        )
    )
    records = [json.loads(line) for line in audit_path.read_text().splitlines()]
    assert records
    assert records[-1]["tool_name"] == "read_application_logs"
    assert records[-1]["correlation_id"] == "COR-TEST-009"
    assert "[REDACTED]" not in records[-1]["summary"]


def test_http_role_authorization_and_payload_limit(tmp_path):
    app = create_mcp_app(
        "reader",
        audit_path=tmp_path / "audit.jsonl",
        root=ROOT,
        demo_status_url="http://127.0.0.1:8000",
    )

    async def invoke(headers, body=b"{}"):
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/mcp",
            "raw_path": b"/mcp",
            "query_string": b"",
            "headers": [
                (k.lower().encode(), v.encode()) for k, v in headers.items()
            ],
            "client": ("127.0.0.1", 1234),
            "server": ("sentinelops-mcp", 8000),
        }
        sent = False

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        messages = []

        async def send(message):
            messages.append(message)

        await app(scope, receive, send)
        return messages

    denied = asyncio.run(
        invoke(
            {
                "host": "sentinelops-mcp:8000",
                "origin": "http://sentinelops-mcp:8000",
                "content-length": "2",
            }
        )
    )
    assert denied[0]["status"] == 403

    mismatched_role = asyncio.run(
        invoke(
            {
                "host": "sentinelops-mcp:8000",
                "origin": "http://sentinelops-mcp:8000",
                "content-length": "2",
                "x-sentinelops-caller-id": "app-orchestrator",
                "x-sentinelops-role": "writer",
            }
        )
    )
    assert mismatched_role[0]["status"] == 403

    oversized = asyncio.run(
        invoke(
            {
                "host": "sentinelops-mcp:8000",
                "origin": "http://sentinelops-mcp:8000",
                "content-length": str(1_048_577),
                "x-sentinelops-caller-id": "app-orchestrator",
                "x-sentinelops-role": "reader",
            }
        )
    )
    assert oversized[0]["status"] == 413
