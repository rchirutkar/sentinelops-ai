from __future__ import annotations

import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from demo_service.main import (
    ACTION_NAME,
    FaultName,
    OperationStatus,
    ResetFaultRequest,
    _fingerprint,
    create_app,
)


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "demo.sqlite3"


@pytest.fixture
def client(database_path):
    with TestClient(create_app(database_path)) as test_client:
        yield test_client


def _activate_all_faults(client: TestClient) -> list[str]:
    names = ["http_500", "high_latency", "configuration_drift"]
    for name in names:
        result = client.post(f"/internal/faults/{name}")
        assert result.status_code == 200
    return sorted(names)


def _reset(client: TestClient, operation_id="OP-RESET-001", incident_id="INC-0001", body=None):
    return client.post(
        "/internal/remediation/reset-fault",
        headers={
            "Idempotency-Key": operation_id,
            "X-Incident-ID": incident_id,
        },
        json=body or {
            "target": "sentinelops-demo",
            "scope": "all_demo_faults",
        },
    )


def _seed_operation(
    database_path,
    operation_id,
    incident_id,
    status,
    pre_state,
):
    request = ResetFaultRequest(target="sentinelops-demo", scope="all_demo_faults")
    fingerprint = _fingerprint(incident_id, request)
    timestamp = "2026-11-28T00:00:00Z"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO operations (
                operation_id, incident_id, action, fingerprint, status,
                pre_state_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                operation_id,
                incident_id,
                ACTION_NAME,
                fingerprint,
                status.value,
                json.dumps(pre_state),
                timestamp,
                timestamp,
            ),
        )
    return fingerprint


def test_health_status_and_logs_are_synthetic_and_bounded(client):
    assert client.get("/health").json() == {
        "service": "sentinelops-demo",
        "status": "ok",
    }
    status = client.get("/api/status").json()
    assert status["status"] == "healthy"
    assert status["active_faults"] == []
    assert status["configuration"] == {
        "expected_profile": "safe",
        "observed_profile": "safe",
    }
    logs = client.get("/api/logs?limit=1")
    assert logs.status_code == 200
    assert len(logs.json()["entries"]) == 1
    assert logs.json()["entries"][0]["source"] == "sentinelops-demo"
    assert client.get("/api/logs?limit=101").status_code == 422


def test_predefined_faults_have_bounded_expected_effects(client):
    assert client.post("/internal/faults/http_500").status_code == 200
    response = client.get("/api/demo")
    assert response.status_code == 500
    assert response.json()["error_code"] == "synthetic_http_500"

    assert client.post("/internal/faults/configuration_drift").status_code == 200
    status = client.get("/api/status").json()
    assert status["configuration"]["observed_profile"] == "drifted"
    assert status["status"] == "degraded"

    assert client.post("/internal/faults/high_latency").status_code == 200
    started = time.perf_counter()
    response = client.get("/api/demo")
    elapsed = time.perf_counter() - started
    assert response.status_code == 500
    assert elapsed < 2


def test_high_latency_fault_is_fixed_and_bounded(client):
    assert client.post("/internal/faults/high_latency").status_code == 200
    started = time.perf_counter()
    response = client.get("/api/demo")
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert elapsed >= 0.20
    assert elapsed < 2


def test_unknown_fault_is_rejected(client):
    response = client.post("/internal/faults/run-command")
    assert response.status_code == 422
    assert response.json()["error_code"] == "invalid_request"


def test_reset_is_allow_listed_verifies_state_and_returns_fingerprint(client):
    expected_pre_state = _activate_all_faults(client)

    response = _reset(client)

    assert response.status_code == 200
    body = response.json()
    assert body["operation_id"] == "OP-RESET-001"
    assert body["incident_id"] == "INC-0001"
    assert body["action"] == "reset_demo_fault"
    assert body["status"] == "success"
    assert len(body["fingerprint"]) == len("sha256:") + 64
    assert body["pre_state"] == expected_pre_state
    assert body["post_state"] == []
    assert body["verified"] is True
    assert client.get("/ready").status_code == 200

    status = client.get("/internal/operations/OP-RESET-001")
    assert status.status_code == 200
    assert status.json() == {
        "operation_id": "OP-RESET-001",
        "status": "success",
        "fingerprint": body["fingerprint"],
    }


def test_status_lookup_returns_not_found_without_extra_data(client):
    response = client.get("/internal/operations/OP-NOT-FOUND")
    assert response.status_code == 200
    assert response.json() == {
        "operation_id": "OP-NOT-FOUND",
        "status": "not_found",
        "fingerprint": None,
    }


def test_operation_status_database_error_returns_structured_failure(
    client, monkeypatch
):
    def fail_connect(_):
        raise sqlite3.OperationalError("simulated database unavailable")

    monkeypatch.setattr("demo_service.main._connect", fail_connect)

    response = client.get("/internal/operations/OP-STATUS-ERROR")

    assert response.status_code == 503
    assert response.json()["status"] == "failure"
    assert response.json()["error_code"] == "operation_status_unavailable"


def test_identical_repeat_returns_original_result_without_resetting_new_fault(client):
    _activate_all_faults(client)
    original = _reset(client)
    assert original.status_code == 200

    client.post("/internal/faults/http_500")
    repeated = _reset(client)

    assert repeated.status_code == 200
    assert repeated.json() == original.json()
    assert client.get("/api/status").json()["active_faults"] == ["http_500"]


def test_same_operation_id_with_different_fingerprint_is_rejected(client):
    first = _reset(client)
    assert first.status_code == 200
    client.post("/internal/faults/http_500")

    conflict = _reset(client, incident_id="INC-0002")

    assert conflict.status_code == 409
    assert conflict.json()["error_code"] == "operation_fingerprint_mismatch"
    assert client.get("/api/status").json()["active_faults"] == ["http_500"]


@pytest.mark.parametrize(
    "body",
    [
        {"target": "sentinelops-demo"},
        {"target": "sentinelops-demo", "scope": "all_demo_faults", "extra": "denied"},
        {"target": "other-service", "scope": "all_demo_faults"},
    ],
)
def test_reset_rejects_missing_extra_or_unapproved_parameters(client, body):
    response = _reset(client, body=body)
    assert response.status_code == 422
    assert response.json()["error_code"] == "invalid_request"
    assert client.get("/internal/operations/OP-RESET-001").json()["status"] == "not_found"


def test_operation_record_survives_app_recreation(database_path):
    with TestClient(create_app(database_path)) as first_client:
        _activate_all_faults(first_client)
        original = _reset(first_client)
        assert original.status_code == 200

    with TestClient(create_app(database_path)) as restarted_client:
        status = restarted_client.get("/internal/operations/OP-RESET-001")
        assert status.status_code == 200
        assert status.json()["status"] == "success"
        assert status.json()["fingerprint"] == original.json()["fingerprint"]


def test_in_progress_operation_survives_app_recreation_without_resetting_again(database_path):
    operation_id = "OP-INTERRUPTED-001"
    incident_id = "INC-INTERRUPTED-001"
    with TestClient(create_app(database_path)) as first_client:
        assert first_client.post("/internal/faults/http_500").status_code == 200
        fingerprint = _seed_operation(
            database_path,
            operation_id,
            incident_id,
            OperationStatus.IN_PROGRESS,
            [FaultName.HTTP_500.value],
        )

    with TestClient(create_app(database_path)) as restarted_client:
        status = restarted_client.get(f"/internal/operations/{operation_id}")
        assert status.json() == {
            "operation_id": operation_id,
            "status": "in_progress",
            "fingerprint": fingerprint,
        }

        repeated = _reset(
            restarted_client,
            operation_id=operation_id,
            incident_id=incident_id,
        )

        assert repeated.status_code == 202
        assert repeated.json()["status"] == "in_progress"
        assert restarted_client.get("/api/status").json()["active_faults"] == [
            "http_500"
        ]
        assert (
            restarted_client.get(f"/internal/operations/{operation_id}").json()[
                "status"
            ]
            == "in_progress"
        )


def test_second_transaction_rollback_persists_failure_and_prevents_replay(database_path):
    operation_id = "OP-DB-FAILURE-001"
    incident_id = "INC-DB-FAILURE-001"
    with TestClient(create_app(database_path)) as client:
        assert client.post("/internal/faults/http_500").status_code == 200
        with sqlite3.connect(database_path) as connection:
            connection.execute(
                """
                CREATE TRIGGER reject_success_update
                BEFORE UPDATE OF status ON operations
                WHEN NEW.status = 'success'
                BEGIN
                    SELECT RAISE(ABORT, 'simulated success-write failure');
                END
                """
            )

        failed = _reset(
            client,
            operation_id=operation_id,
            incident_id=incident_id,
        )

        assert failed.status_code == 503
        assert failed.json()["status"] == "failure"
        assert failed.json()["error_code"] == "operation_execution_failed"
        assert client.get("/api/status").json()["active_faults"] == ["http_500"]
        assert client.get(f"/internal/operations/{operation_id}").json()["status"] == (
            "failure"
        )

        repeated = _reset(
            client,
            operation_id=operation_id,
            incident_id=incident_id,
        )
        assert repeated.status_code == 200
        assert repeated.json()["status"] == "failure"
        assert client.get("/api/status").json()["active_faults"] == ["http_500"]

    with TestClient(create_app(database_path)) as restarted_client:
        status = restarted_client.get(f"/internal/operations/{operation_id}")
        assert status.json()["status"] == "failure"
        assert restarted_client.get("/api/status").json()["active_faults"] == [
            "http_500"
        ]


def test_initial_operation_write_failure_does_not_reset_faults(client, database_path):
    assert client.post("/internal/faults/http_500").status_code == 200
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_operation_insert
            BEFORE INSERT ON operations
            BEGIN
                SELECT RAISE(ABORT, 'simulated operation-record failure');
            END
            """
        )

    response = _reset(client)

    assert response.status_code == 503
    assert response.json()["status"] == "failure"
    assert response.json()["error_code"] == "operation_record_unavailable"
    assert client.get("/internal/operations/OP-RESET-001").json()["status"] == (
        "not_found"
    )
    assert client.get("/api/status").json()["active_faults"] == ["http_500"]


def test_verification_mismatch_persists_uncertain_state_across_app_recreation(
    database_path,
):
    operation_id = "OP-UNCERTAIN-001"
    incident_id = "INC-UNCERTAIN-001"
    with TestClient(create_app(database_path)) as client:
        assert client.post("/internal/faults/http_500").status_code == 200
        with sqlite3.connect(database_path) as connection:
            connection.execute(
                """
                CREATE TRIGGER restore_http_500_after_reset
                AFTER UPDATE OF active ON demo_faults
                WHEN NEW.name = 'http_500' AND NEW.active = 0
                BEGIN
                    UPDATE demo_faults
                    SET active = 1, updated_at = NEW.updated_at
                    WHERE name = NEW.name;
                END
                """
            )

        uncertain = _reset(
            client,
            operation_id=operation_id,
            incident_id=incident_id,
        )

        assert uncertain.status_code == 503
        assert uncertain.json()["status"] == "uncertain"
        assert uncertain.json()["error_code"] == "post_commit_verification_failed"
        assert client.get(f"/internal/operations/{operation_id}").json()["status"] == (
            "uncertain"
        )
        assert client.get("/api/status").json()["active_faults"] == ["http_500"]

    with TestClient(create_app(database_path)) as restarted_client:
        status = restarted_client.get(f"/internal/operations/{operation_id}")
        assert status.json()["status"] == "uncertain"

        repeated = _reset(
            restarted_client,
            operation_id=operation_id,
            incident_id=incident_id,
        )
        assert repeated.status_code == 200
        assert repeated.json()["status"] == "uncertain"
        assert restarted_client.get("/api/status").json()["active_faults"] == [
            "http_500"
        ]


def test_concurrent_same_operation_id_executes_once(client, database_path):
    _activate_all_faults(client)

    def send_reset(_):
        return _reset(client)

    with ThreadPoolExecutor(max_workers=8) as executor:
        responses = list(executor.map(send_reset, range(8)))

    assert all(response.status_code in (200, 202) for response in responses)
    assert all(response.json()["fingerprint"] == responses[0].json()["fingerprint"] for response in responses)
    assert client.get("/api/status").json()["active_faults"] == []
    with sqlite3.connect(database_path) as connection:
        row_count = connection.execute(
            "SELECT COUNT(*) FROM operations WHERE operation_id = ?",
            ("OP-RESET-001",),
        ).fetchone()[0]
    assert row_count == 1


def test_openapi_and_public_docs_are_disabled(client):
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
