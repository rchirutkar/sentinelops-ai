from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Path as PathParameter, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

SERVICE_NAME = "sentinelops-demo"
ACTION_NAME = "reset_demo_fault"
HIGH_LATENCY_SECONDS = 0.25
MAX_LOG_SLICE = 100
OPERATION_ID_PATTERN = r"^OP-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$"
INCIDENT_ID_PATTERN = r"^INC-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$"
FINGERPRINT_PATTERN = re.compile(r"^sha256:[a-f0-9]{64}$")


class FaultName(str, Enum):
    HTTP_500 = "http_500"
    HIGH_LATENCY = "high_latency"
    CONFIGURATION_DRIFT = "configuration_drift"


class OperationStatus(str, Enum):
    SUCCESS = "success"
    IN_PROGRESS = "in_progress"
    FAILURE = "failure"
    UNCERTAIN = "uncertain"
    NOT_FOUND = "not_found"


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HealthResponse(ClosedModel):
    service: Literal["sentinelops-demo"]
    status: Literal["ok"]


class ReadinessResponse(ClosedModel):
    service: Literal["sentinelops-demo"]
    ready: bool
    active_faults: list[FaultName]


class ConfigurationState(ClosedModel):
    expected_profile: Literal["safe"]
    observed_profile: Literal["safe", "drifted"]


class StatusResponse(ClosedModel):
    service: Literal["sentinelops-demo"]
    status: Literal["healthy", "degraded"]
    active_faults: list[FaultName]
    configuration: ConfigurationState


class LogEntry(ClosedModel):
    timestamp: str
    level: Literal["INFO", "WARN", "ERROR"]
    source: Literal["sentinelops-demo"]
    message: str


class LogsResponse(ClosedModel):
    entries: list[LogEntry]
    limit: int


class DemoResponse(ClosedModel):
    service: Literal["sentinelops-demo"]
    status: Literal["ok", "degraded"]
    configuration: ConfigurationState


class FaultActivationResponse(ClosedModel):
    fault: FaultName
    active: Literal[True]


class ResetFaultRequest(ClosedModel):
    target: Literal["sentinelops-demo"]
    scope: Literal["all_demo_faults"]


class RemediationResponse(ClosedModel):
    operation_id: str
    incident_id: str
    action: Literal["reset_demo_fault"]
    status: OperationStatus
    fingerprint: str
    pre_state: list[FaultName] | None = None
    post_state: list[FaultName] | None = None
    verified: bool | None = None
    error_code: str | None = None


class OperationStatusResponse(ClosedModel):
    operation_id: str
    status: OperationStatus
    fingerprint: str | None


class ErrorResponse(ClosedModel):
    status: Literal["failure", "uncertain"]
    error_code: str
    message: str
    operation_id: str | None = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path, timeout=5.0, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA synchronous = FULL")
    return connection


def _initialize_database(database_path: Path) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = _connect(database_path)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS demo_faults (
                name TEXT PRIMARY KEY,
                active INTEGER NOT NULL CHECK (active IN (0, 1)),
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS operations (
                operation_id TEXT PRIMARY KEY,
                incident_id TEXT NOT NULL,
                action TEXT NOT NULL CHECK (action = 'reset_demo_fault'),
                fingerprint TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('success', 'in_progress', 'failure', 'uncertain')
                ),
                pre_state_json TEXT NOT NULL,
                post_state_json TEXT,
                verified INTEGER CHECK (verified IN (0, 1)),
                error_code TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO demo_faults (name, active, updated_at)
            VALUES (?, 0, ?)
            """,
            [(fault.value, _utc_now()) for fault in FaultName],
        )
        connection.commit()
    finally:
        connection.close()


def _active_faults(connection: sqlite3.Connection) -> list[FaultName]:
    rows = connection.execute(
        "SELECT name FROM demo_faults WHERE active = 1 ORDER BY name"
    ).fetchall()
    return [FaultName(row["name"]) for row in rows]


def _fingerprint(incident_id: str, request: ResetFaultRequest) -> str:
    canonical_request = {
        "incident_id": incident_id,
        "action": ACTION_NAME,
        "parameters": request.model_dump(mode="json"),
    }
    encoded = json.dumps(canonical_request, sort_keys=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _remediation_from_row(row: sqlite3.Row) -> RemediationResponse:
    pre_state = [FaultName(value) for value in json.loads(row["pre_state_json"])]
    post_state = (
        [FaultName(value) for value in json.loads(row["post_state_json"])]
        if row["post_state_json"] is not None
        else None
    )
    return RemediationResponse(
        operation_id=row["operation_id"],
        incident_id=row["incident_id"],
        action=ACTION_NAME,
        status=OperationStatus(row["status"]),
        fingerprint=row["fingerprint"],
        pre_state=pre_state,
        post_state=post_state,
        verified=bool(row["verified"]) if row["verified"] is not None else None,
        error_code=row["error_code"],
    )


def _record_operation_error(
    database_path: Path,
    operation_id: str,
    fingerprint: str,
    status: OperationStatus,
    error_code: str,
) -> sqlite3.Row | None:
    connection = _connect(database_path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
        ).fetchone()
        if row is None or row["fingerprint"] != fingerprint:
            connection.rollback()
            return None
        if row["status"] != OperationStatus.IN_PROGRESS.value:
            connection.rollback()
            return row

        post_state = _active_faults(connection)
        updated = connection.execute(
            """
            UPDATE operations
            SET status = ?, post_state_json = ?, verified = 0, error_code = ?,
                updated_at = ?
            WHERE operation_id = ? AND fingerprint = ? AND status = 'in_progress'
            """,
            (
                status.value,
                json.dumps([fault.value for fault in post_state]),
                error_code,
                _utc_now(),
                operation_id,
                fingerprint,
            ),
        )
        if updated.rowcount != 1:
            connection.rollback()
            return connection.execute(
                "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
            ).fetchone()

        connection.commit()
        return connection.execute(
            "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
        ).fetchone()
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_app(database_path: str | Path | None = None) -> FastAPI:
    path = Path(
        database_path or os.environ.get("DEMO_DB_PATH", "/data/operations.sqlite3")
    ).expanduser()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        _initialize_database(path)
        yield

    app = FastAPI(
        title="SentinelOps Synthetic Demo Service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request, __: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                status="failure",
                error_code="invalid_request",
                message="Request did not match the closed service schema.",
            ).model_dump(mode="json"),
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(_: Request, exception: HTTPException) -> JSONResponse:
        detail = exception.detail if isinstance(exception.detail, dict) else {}
        return JSONResponse(
            status_code=exception.status_code,
            content=ErrorResponse(
                status=detail.get("status", "failure"),
                error_code=detail.get("error_code", "request_failed"),
                message=detail.get("message", "The request could not be completed."),
                operation_id=detail.get("operation_id"),
            ).model_dump(mode="json"),
        )

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(service=SERVICE_NAME, status="ok")

    @app.get("/ready", response_model=ReadinessResponse)
    def readiness(response: Response) -> ReadinessResponse:
        connection = _connect(path)
        try:
            faults = _active_faults(connection)
        finally:
            connection.close()
        ready = not faults
        response.status_code = 200 if ready else 503
        return ReadinessResponse(service=SERVICE_NAME, ready=ready, active_faults=faults)

    @app.get("/api/status", response_model=StatusResponse)
    def application_status() -> StatusResponse:
        connection = _connect(path)
        try:
            faults = _active_faults(connection)
        finally:
            connection.close()
        drifted = FaultName.CONFIGURATION_DRIFT in faults
        return StatusResponse(
            service=SERVICE_NAME,
            status="degraded" if faults else "healthy",
            active_faults=faults,
            configuration=ConfigurationState(
                expected_profile="safe",
                observed_profile="drifted" if drifted else "safe",
            ),
        )

    @app.get("/api/logs", response_model=LogsResponse)
    def application_logs(
        limit: Annotated[int, Query(ge=1, le=MAX_LOG_SLICE)] = 50,
    ) -> LogsResponse:
        connection = _connect(path)
        try:
            rows = connection.execute(
                "SELECT name, updated_at FROM demo_faults WHERE active = 1 ORDER BY name"
            ).fetchall()
        finally:
            connection.close()
        if rows:
            entries = [
                LogEntry(
                    timestamp=row["updated_at"],
                    level="ERROR" if row["name"] == FaultName.HTTP_500.value else "WARN",
                    source=SERVICE_NAME,
                    message=f"Synthetic fault active: {row['name']}",
                )
                for row in rows
            ]
        else:
            entries = [
                LogEntry(
                    timestamp=_utc_now(),
                    level="INFO",
                    source=SERVICE_NAME,
                    message="Synthetic demo service is ready.",
                )
            ]
        return LogsResponse(entries=entries[:limit], limit=limit)

    @app.get("/api/demo", response_model=DemoResponse)
    async def business_status() -> DemoResponse:
        connection = _connect(path)
        try:
            faults = _active_faults(connection)
        finally:
            connection.close()
        if FaultName.HTTP_500 in faults:
            raise HTTPException(
                status_code=500,
                detail={
                    "error_code": "synthetic_http_500",
                    "message": "A predefined synthetic HTTP 500 fault is active.",
                },
            )
        if FaultName.HIGH_LATENCY in faults:
            await asyncio.sleep(HIGH_LATENCY_SECONDS)
        drifted = FaultName.CONFIGURATION_DRIFT in faults
        return DemoResponse(
            service=SERVICE_NAME,
            status="degraded" if faults else "ok",
            configuration=ConfigurationState(
                expected_profile="safe",
                observed_profile="drifted" if drifted else "safe",
            ),
        )

    @app.post("/internal/faults/{fault_name}", response_model=FaultActivationResponse)
    def activate_fault(fault_name: FaultName) -> FaultActivationResponse:
        connection = _connect(path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "UPDATE demo_faults SET active = 1, updated_at = ? WHERE name = ?",
                (_utc_now(), fault_name.value),
            )
            connection.commit()
        except sqlite3.Error:
            connection.rollback()
            raise
        finally:
            connection.close()
        return FaultActivationResponse(fault=fault_name, active=True)

    @app.post("/internal/remediation/reset-fault", response_model=RemediationResponse)
    def reset_demo_fault(
        request: ResetFaultRequest,
        response: Response,
        operation_id: Annotated[
            str,
            Header(
                alias="Idempotency-Key",
                min_length=4,
                max_length=64,
                pattern=OPERATION_ID_PATTERN,
            ),
        ],
        incident_id: Annotated[
            str,
            Header(
                alias="X-Incident-ID",
                min_length=5,
                max_length=64,
                pattern=INCIDENT_ID_PATTERN,
            ),
        ],
    ) -> RemediationResponse:
        fingerprint = _fingerprint(incident_id, request)
        connection: sqlite3.Connection | None = None
        record_transaction_started = False
        record_commit_attempted = False
        try:
            connection = _connect(path)
            connection.execute("BEGIN IMMEDIATE")
            record_transaction_started = True
            existing = connection.execute(
                "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            if existing is not None:
                connection.rollback()
                if existing["fingerprint"] != fingerprint:
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "error_code": "operation_fingerprint_mismatch",
                            "message": "Operation ID is already bound to another request.",
                            "operation_id": operation_id,
                        },
                    )
                result = _remediation_from_row(existing)
                response.status_code = (
                    202 if result.status == OperationStatus.IN_PROGRESS else 200
                )
                return result

            pre_state = _active_faults(connection)
            now = _utc_now()
            connection.execute(
                """
                INSERT INTO operations (
                    operation_id, incident_id, action, fingerprint, status,
                    pre_state_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'in_progress', ?, ?, ?)
                """,
                (
                    operation_id,
                    incident_id,
                    ACTION_NAME,
                    fingerprint,
                    json.dumps([fault.value for fault in pre_state]),
                    now,
                    now,
                ),
            )
            record_commit_attempted = True
            connection.commit()
        except sqlite3.Error as error:
            rollback_succeeded = not record_transaction_started
            if connection is not None and record_transaction_started:
                try:
                    connection.rollback()
                    rollback_succeeded = True
                except sqlite3.Error:
                    rollback_succeeded = False
            outcome = (
                OperationStatus.UNCERTAIN
                if record_commit_attempted or not rollback_succeeded
                else OperationStatus.FAILURE
            )
            raise HTTPException(
                status_code=503,
                detail={
                    "status": outcome.value,
                    "error_code": (
                        "operation_record_outcome_uncertain"
                        if outcome == OperationStatus.UNCERTAIN
                        else "operation_record_unavailable"
                    ),
                    "message": (
                        "Reconcile the operation by its original ID; do not retry."
                        if outcome == OperationStatus.UNCERTAIN
                        else "Operation state could not be recorded; no reset was executed."
                    ),
                    "operation_id": operation_id,
                },
            ) from error
        finally:
            if connection is not None:
                connection.close()

        connection: sqlite3.Connection | None = None
        transaction_started = False
        commit_attempted = False
        try:
            connection = _connect(path)
            connection.execute("BEGIN IMMEDIATE")
            transaction_started = True
            row = connection.execute(
                "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            if row is None or row["fingerprint"] != fingerprint:
                connection.rollback()
                raise HTTPException(
                    status_code=503,
                    detail={
                        "status": "uncertain",
                        "error_code": "operation_reconciliation_required",
                        "message": "Operation state changed unexpectedly; reconcile by operation ID.",
                        "operation_id": operation_id,
                    },
                )
            if row["status"] != OperationStatus.IN_PROGRESS.value:
                connection.rollback()
                result = _remediation_from_row(row)
                response.status_code = (
                    202 if result.status == OperationStatus.IN_PROGRESS else 200
                )
                return result

            connection.execute(
                "UPDATE demo_faults SET active = 0, updated_at = ?", (_utc_now(),)
            )
            post_state = _active_faults(connection)
            verified = not post_state
            status = OperationStatus.SUCCESS if verified else OperationStatus.UNCERTAIN
            connection.execute(
                """
                UPDATE operations
                SET status = ?, post_state_json = ?, verified = ?, error_code = ?,
                    updated_at = ?
                WHERE operation_id = ? AND fingerprint = ?
                """,
                (
                    status.value,
                    json.dumps([fault.value for fault in post_state]),
                    int(verified),
                    None if verified else "post_state_verification_failed",
                    _utc_now(),
                    operation_id,
                    fingerprint,
                ),
            )
            commit_attempted = True
            connection.commit()
        except sqlite3.Error as error:
            rollback_succeeded = not transaction_started
            if connection is not None and transaction_started:
                try:
                    connection.rollback()
                    rollback_succeeded = True
                except sqlite3.Error:
                    rollback_succeeded = False

            outcome = (
                OperationStatus.FAILURE
                if rollback_succeeded and not commit_attempted
                else OperationStatus.UNCERTAIN
            )
            error_code = (
                "operation_execution_failed"
                if outcome == OperationStatus.FAILURE
                else "operation_outcome_uncertain"
            )
            try:
                persisted = _record_operation_error(
                    path, operation_id, fingerprint, outcome, error_code
                )
            except sqlite3.Error as persistence_error:
                raise HTTPException(
                    status_code=503,
                    detail={
                        "status": "uncertain",
                        "error_code": "operation_outcome_persistence_failed",
                        "message": "Reconcile the stored operation state; do not retry.",
                        "operation_id": operation_id,
                    },
                ) from persistence_error

            if persisted is None:
                raise HTTPException(
                    status_code=503,
                    detail={
                        "status": "uncertain",
                        "error_code": "operation_reconciliation_required",
                        "message": "Operation state could not be matched; do not retry.",
                        "operation_id": operation_id,
                    },
                ) from error

            persisted_status = OperationStatus(persisted["status"])
            if persisted_status == OperationStatus.SUCCESS:
                pass
            elif persisted_status == OperationStatus.FAILURE:
                raise HTTPException(
                    status_code=503,
                    detail={
                        "status": "failure",
                        "error_code": persisted["error_code"],
                        "message": "The remediation transaction rolled back; do not retry automatically.",
                        "operation_id": operation_id,
                    },
                ) from error
            else:
                raise HTTPException(
                    status_code=503,
                    detail={
                        "status": "uncertain",
                        "error_code": persisted["error_code"] or error_code,
                        "message": "Reconcile the stored operation state; do not retry.",
                        "operation_id": operation_id,
                    },
                ) from error
        finally:
            if connection is not None:
                connection.close()

        verification: sqlite3.Connection | None = None
        try:
            verification = _connect(path)
            stored = verification.execute(
                "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
            ).fetchone()
            remaining_faults = _active_faults(verification)
        except sqlite3.Error as error:
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "uncertain",
                    "error_code": "post_commit_verification_unavailable",
                    "message": "Reconcile the operation status before reporting success.",
                    "operation_id": operation_id,
                },
            ) from error
        finally:
            if verification is not None:
                verification.close()

        if (
            stored is None
            or stored["fingerprint"] != fingerprint
            or stored["status"] != OperationStatus.SUCCESS.value
            or not bool(stored["verified"])
            or remaining_faults
        ):
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "uncertain",
                    "error_code": "post_commit_verification_failed",
                    "message": "Persisted operation and synthetic state did not verify.",
                    "operation_id": operation_id,
                },
            )
        return _remediation_from_row(stored)

    @app.get(
        "/internal/operations/{operation_id}",
        response_model=OperationStatusResponse,
    )
    def operation_status(
        operation_id: Annotated[
            str,
            PathParameter(
                min_length=4,
                max_length=64,
                pattern=OPERATION_ID_PATTERN,
            ),
        ],
    ) -> OperationStatusResponse:
        connection: sqlite3.Connection | None = None
        try:
            connection = _connect(path)
            row = connection.execute(
                "SELECT operation_id, status, fingerprint FROM operations WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
        except sqlite3.Error as error:
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "failure",
                    "error_code": "operation_status_unavailable",
                    "message": "Operation status could not be read.",
                    "operation_id": operation_id,
                },
            ) from error
        finally:
            if connection is not None:
                connection.close()
        if row is None:
            return OperationStatusResponse(
                operation_id=operation_id,
                status=OperationStatus.NOT_FOUND,
                fingerprint=None,
            )
        return OperationStatusResponse(
            operation_id=row["operation_id"],
            status=OperationStatus(row["status"]),
            fingerprint=row["fingerprint"],
        )

    return app


app = create_app()
