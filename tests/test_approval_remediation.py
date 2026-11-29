from __future__ import annotations

import concurrent.futures
from datetime import datetime, timedelta, timezone
import threading

import httpx
import pytest

from app.approval import AuthenticatedOperator, HumanApprovalService
from mcp_servers.server import (
    APPLICATION_ONLY_TOOLS,
    ExecuteApprovedRemediationInput,
    GetOperationStatusInput,
    MCPTools,
    RegisterApprovedExecutionInput,
)


INCIDENT_ID = "INC-SYN-HTTP500-001"
CORRELATION_ID = "COR-T07-TEST-001"
OPERATION_ID = "OP-T07-TEST-001"
PARAMETERS = {"target": "sentinelops-demo", "scope": "all_demo_faults"}


def make_tools(tmp_path, demo_url="http://127.0.0.1:8000"):
    return MCPTools(
        audit_path=tmp_path / "audit.jsonl",
        approval_db_path=tmp_path / "approvals.sqlite3",
        root=tmp_path,
        demo_status_url=demo_url,
    )


def register(tools, **overrides):
    values = {
        "incident_id": INCIDENT_ID,
        "action": "reset_demo_fault",
        "parameters": PARAMETERS,
        "decision": "approved",
        "operator_id": "operator-1",
        "expiry": (
            datetime.now(timezone.utc) + timedelta(minutes=5)
        ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "operation_id": OPERATION_ID,
        "correlation_id": CORRELATION_ID,
        "caller_id": "sentinelops-app",
    }
    values.update(overrides)
    return tools.register_approved_execution(
        RegisterApprovedExecutionInput.model_validate(values)
    )


def execute(tools, approval_ref, **overrides):
    values = {
        "incident_id": INCIDENT_ID,
        "action": "reset_demo_fault",
        "parameters": PARAMETERS,
        "approval_ref": approval_ref,
        "operator_id": "operator-1",
        "operation_id": OPERATION_ID,
        "correlation_id": CORRELATION_ID,
        "caller_id": "sentinelops-app",
    }
    values.update(overrides)
    return tools.execute_approved_remediation(
        ExecuteApprovedRemediationInput.model_validate(values)
    )


def status(tools, approval_ref, **overrides):
    values = {
        "operation_id": OPERATION_ID,
        "approval_ref": approval_ref,
        "incident_id": INCIDENT_ID,
        "action": "reset_demo_fault",
        "parameters": PARAMETERS,
        "operator_id": "operator-1",
        "correlation_id": CORRELATION_ID,
        "caller_id": "sentinelops-app",
    }
    values.update(overrides)
    return tools.get_operation_status(
        GetOperationStatusInput.model_validate(values)
    )


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self._body


def test_human_approval_and_rejection(tmp_path):
    tools = make_tools(tmp_path)
    operator = AuthenticatedOperator("operator-1")

    approved = HumanApprovalService(tools, operator)
    proposal = approved.present(
        incident_id=INCIDENT_ID,
        action="reset_demo_fault",
        parameters=PARAMETERS,
        correlation_id=CORRELATION_ID,
        operation_id=OPERATION_ID,
    )
    assert proposal.operation_id == OPERATION_ID
    approved_result = approved.approve(expiry_seconds=60)
    assert approved_result["status"] == "approved"

    rejected = HumanApprovalService(tools, operator)
    rejected.present(
        incident_id=INCIDENT_ID,
        action="reset_demo_fault",
        parameters=PARAMETERS,
        correlation_id=CORRELATION_ID,
        operation_id="OP-T07-REJECT-001",
    )
    rejection = rejected.reject()
    assert rejection.status == "rejected"
    assert rejection.operator_id == "operator-1"


def test_registration_rejects_expired_approval(tmp_path):
    tools = make_tools(tmp_path)
    expired = (
        datetime.now(timezone.utc) - timedelta(seconds=1)
    ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    result = register(tools, expiry=expired)
    assert result["status"] == "failure"
    assert result["error_code"] == "approval_registration_failed"


@pytest.mark.parametrize(
    "overrides",
    [
        {"action": "restart_demo_container"},
        {"parameters": {"target": "other-demo", "scope": "all_demo_faults"}},
        {"parameters": {"target": "sentinelops-demo", "scope": "one_fault"}},
        {"caller_id": "untrusted-caller"},
    ],
)
def test_registration_rejects_binding_and_caller_errors(tmp_path, overrides):
    tools = make_tools(tmp_path)
    values = {
        "incident_id": INCIDENT_ID,
        "action": "reset_demo_fault",
        "parameters": PARAMETERS,
        "decision": "approved",
        "operator_id": "operator-1",
        "expiry": (
            datetime.now(timezone.utc) + timedelta(minutes=5)
        ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "operation_id": OPERATION_ID,
        "correlation_id": CORRELATION_ID,
        "caller_id": "sentinelops-app",
    }
    values.update(overrides)
    payload = None
    try:
        payload = RegisterApprovedExecutionInput.model_validate(values)
    except Exception:
        payload = None
    result = (
        tools.register_approved_execution(payload)
        if payload is not None
        else {"status": "failure"}
    )
    assert result["status"] == "failure"


def test_single_use_replay_and_wrong_operator(tmp_path, monkeypatch):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]

    post_calls = []

    class DemoClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            post_calls.append(True)
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "incident_id": INCIDENT_ID,
                    "action": "reset_demo_fault",
                    "status": "success",
                    "fingerprint": "sha256:" + "0" * 64,
                    "verified": True,
                },
            )

        def get(self, *args, **kwargs):
            import hashlib
            import json

            canonical = json.dumps(
                {
                    "incident_id": INCIDENT_ID,
                    "action": "reset_demo_fault",
                    "parameters": PARAMETERS,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "status": "success",
                    "fingerprint": "sha256:" + hashlib.sha256(canonical).hexdigest(),
                },
            )

    monkeypatch.setattr(httpx, "Client", DemoClient)
    first = execute(tools, approval_ref)
    assert first["status"] == "success"
    replay = execute(tools, approval_ref)
    assert replay["status"] == "failure"
    assert replay["error_code"] == "approval_consumption_failed"
    assert len(post_calls) == 1

    tools2 = make_tools(tmp_path / "wrong")
    registration2 = register(tools2)
    wrong = execute(
        tools2,
        registration2["approval_ref"],
        operator_id="wrong-operator",
    )
    assert wrong["status"] == "failure"
    assert wrong["error_code"] == "approval_consumption_failed"


def test_concurrent_consumption_allows_one(tmp_path, monkeypatch):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]

    class DemoClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            import hashlib
            import json

            canonical = json.dumps(
                {
                    "incident_id": INCIDENT_ID,
                    "action": "reset_demo_fault",
                    "parameters": PARAMETERS,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "incident_id": INCIDENT_ID,
                    "action": "reset_demo_fault",
                    "status": "success",
                    "fingerprint": "sha256:" + hashlib.sha256(canonical).hexdigest(),
                    "verified": True,
                },
            )

        def get(self, *args, **kwargs):
            import hashlib
            import json

            canonical = json.dumps(
                {
                    "incident_id": INCIDENT_ID,
                    "action": "reset_demo_fault",
                    "parameters": PARAMETERS,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "status": "success",
                    "fingerprint": "sha256:" + hashlib.sha256(canonical).hexdigest(),
                },
            )

    monkeypatch.setattr(httpx, "Client", DemoClient)
    barrier = threading.Barrier(2)

    def consume():
        barrier.wait()
        return execute(tools, approval_ref)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: consume(), range(2)))
    successes = [item for item in results if item["status"] == "success"]
    failures = [item for item in results if item["status"] != "success"]
    assert len(successes) == 1
    assert len(failures) == 1


def test_audit_failure_consumes_approval_but_sends_no_remediation(tmp_path, monkeypatch):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]

    def fail_audit(_record):
        raise RuntimeError("simulated audit unavailable")

    monkeypatch.setattr(tools.audit, "append", fail_audit)
    post_calls = []

    class DemoClient:
        def post(self, *args, **kwargs):
            post_calls.append(True)
            raise AssertionError("remediation must not be sent")

        def get(self, *args, **kwargs):
            raise AssertionError("status must not be queried")

    monkeypatch.setattr(httpx, "Client", lambda *args, **kwargs: DemoClient())
    result = execute(tools, approval_ref)
    assert result["status"] == "uncertain"
    assert result["error_code"] == "pre_execution_audit_failed"
    assert post_calls == []

    replay = execute(tools, approval_ref)
    assert replay["status"] == "failure"
    assert replay["error_code"] == "approval_consumption_failed"


@pytest.mark.parametrize(
    "demo_state",
    ["in_progress", "failure", "uncertain", "not_found"],
)
def test_operation_status_outcomes_are_bounded_no_retry(tmp_path, monkeypatch, demo_state):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]
    get_calls = []

    class DemoClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return FakeResponse(
                503,
                {
                    "status": demo_state,
                    "error_code": "operation_" + demo_state,
                    "operation_id": OPERATION_ID,
                },
            )

        def get(self, *args, **kwargs):
            get_calls.append(True)
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "status": demo_state,
                    "fingerprint": (
                        "sha256:" + "0" * 64
                        if demo_state != "not_found"
                        else None
                    ),
                },
            )

    monkeypatch.setattr(httpx, "Client", DemoClient)
    result = execute(tools, approval_ref)
    assert result["status"] in {"in_progress", "failure", "uncertain", "not_found"}
    assert len(get_calls) <= 1


def test_fingerprint_mismatch_is_rejected_without_retry(tmp_path, monkeypatch):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]
    post_calls = []

    class DemoClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            post_calls.append(True)
            return FakeResponse(
                409,
                {
                    "error_code": "operation_fingerprint_mismatch",
                    "operation_id": OPERATION_ID,
                },
            )

    monkeypatch.setattr(httpx, "Client", DemoClient)
    result = execute(tools, approval_ref)
    assert result["status"] == "failure"
    assert result["error_code"] == "operation_fingerprint_mismatch"
    assert len(post_calls) == 1


def test_wrong_incident_action_parameter_and_operator_bindings(tmp_path):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]

    wrong_incident = execute(tools, approval_ref, incident_id="INC-SYN-LATENCY-001")
    assert wrong_incident["status"] == "failure"

    tools2 = make_tools(tmp_path / "second")
    registration2 = register(tools2)
    with pytest.raises(Exception):
        execute(
            tools2,
            registration2["approval_ref"],
            action="restart_demo_container",
        )

    tools3 = make_tools(tmp_path / "third")
    registration3 = register(tools3)
    with pytest.raises(Exception):
        execute(
            tools3,
            registration3["approval_ref"],
            parameters={"target": "sentinelops-demo", "scope": "one_fault"},
        )

    tools4 = make_tools(tmp_path / "fourth")
    registration4 = register(tools4)
    wrong_operator = execute(
        tools4,
        registration4["approval_ref"],
        operator_id="wrong-operator",
    )
    assert wrong_operator["status"] == "failure"
    assert wrong_operator["error_code"] == "approval_consumption_failed"


def test_llm_cannot_discover_application_only_operations():
    assert set(APPLICATION_ONLY_TOOLS) == {
        "register_approved_execution",
        "execute_approved_remediation",
        "get_operation_status",
    }


def test_success_reconciles_persisted_status(tmp_path, monkeypatch):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]

    import hashlib
    import json

    canonical = json.dumps(
        {
            "incident_id": INCIDENT_ID,
            "action": "reset_demo_fault",
            "parameters": PARAMETERS,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    fingerprint = "sha256:" + hashlib.sha256(canonical).hexdigest()

    class DemoClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "incident_id": INCIDENT_ID,
                    "action": "reset_demo_fault",
                    "status": "success",
                    "fingerprint": fingerprint,
                    "verified": True,
                },
            )

        def get(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "status": "success",
                    "fingerprint": fingerprint,
                },
            )

    monkeypatch.setattr(httpx, "Client", DemoClient)
    result = execute(tools, approval_ref)
    assert result["status"] == "success"
    assert result["fingerprint"] == fingerprint


def test_status_rejects_wrong_caller_and_fingerprint(tmp_path, monkeypatch):
    tools = make_tools(tmp_path)
    registration = register(tools)
    approval_ref = registration["approval_ref"]

    wrong_caller = status(
        tools,
        approval_ref,
        caller_id="untrusted-caller",
    )
    assert wrong_caller["status"] == "failure"

    class DemoClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            return FakeResponse(
                200,
                {
                    "operation_id": OPERATION_ID,
                    "status": "success",
                    "fingerprint": "sha256:" + "f" * 64,
                },
            )

    monkeypatch.setattr(httpx, "Client", DemoClient)
    mismatch = status(tools, approval_ref)
    assert mismatch["status"] == "failure"
    assert mismatch["error_code"] == "operation_fingerprint_mismatch"
