from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


INCIDENT_ID_PATTERN = r"^INC-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$"
OPERATION_ID_PATTERN = r"^OP-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$"
CORRELATION_ID_PATTERN = r"^COR-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$"
CALLER_ID_PATTERN = r"^([A-Za-z0-9][A-Za-z0-9._:@/-]{2,79})$"


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RemediationParameters(ClosedModel):
    target: Literal["sentinelops-demo"]
    scope: Literal["all_demo_faults"]


class RemediationProposal(ClosedModel):
    incident_id: str = Field(pattern=INCIDENT_ID_PATTERN, max_length=64)
    action: Literal["reset_demo_fault"]
    parameters: RemediationParameters
    operation_id: str = Field(pattern=OPERATION_ID_PATTERN, max_length=64)
    correlation_id: str = Field(pattern=CORRELATION_ID_PATTERN, max_length=64)


class RejectionRecord(ClosedModel):
    status: Literal["rejected"]
    incident_id: str = Field(pattern=INCIDENT_ID_PATTERN, max_length=64)
    operation_id: str = Field(pattern=OPERATION_ID_PATTERN, max_length=64)
    operator_id: str = Field(pattern=CALLER_ID_PATTERN, max_length=80)


@dataclass(frozen=True)
class AuthenticatedOperator:
    operator_id: str

    def __post_init__(self) -> None:
        if not re.fullmatch(CALLER_ID_PATTERN, self.operator_id):
            raise ValueError("invalid authenticated operator identity")


class HumanApprovalService:
    def __init__(self, mcp, operator: AuthenticatedOperator) -> None:
        self.mcp = mcp
        self.operator = operator
        self._proposal: RemediationProposal | None = None
        self._approval_ref: str | None = None

    def generate_operation_id(self) -> str:
        suffix = secrets.token_hex(12)
        return f"OP-{suffix}"

    def present(
        self,
        *,
        incident_id: str,
        action: str,
        parameters: dict,
        correlation_id: str,
        operation_id: str | None = None,
    ) -> RemediationProposal:
        if action != "reset_demo_fault":
            raise ValueError("only reset_demo_fault may be proposed")
        if operation_id is None:
            operation_id = self.generate_operation_id()
        proposal = RemediationProposal(
            incident_id=incident_id,
            action="reset_demo_fault",
            parameters=RemediationParameters.model_validate(parameters),
            operation_id=operation_id,
            correlation_id=correlation_id,
        )
        self._proposal = proposal
        return proposal

    def reject(self) -> RejectionRecord:
        if self._proposal is None:
            raise RuntimeError("no remediation proposal is pending")
        result = RejectionRecord(
            status="rejected",
            incident_id=self._proposal.incident_id,
            operation_id=self._proposal.operation_id,
            operator_id=self.operator.operator_id,
        )
        self._proposal = None
        return result

    def approve(
        self,
        *,
        expiry_seconds: int = 300,
    ) -> dict:
        if self._proposal is None:
            raise RuntimeError("no remediation proposal is pending")
        if (
            isinstance(expiry_seconds, bool)
            or not isinstance(expiry_seconds, int)
            or not 1 <= expiry_seconds <= 3600
        ):
            raise ValueError("invalid approval expiry")
        proposal = self._proposal
        expiry = (
            datetime.now(timezone.utc) + timedelta(seconds=expiry_seconds)
        ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        registered = self.mcp.register_approved_execution(
            __import__(
                "mcp_servers.server",
                fromlist=["RegisterApprovedExecutionInput"],
            ).RegisterApprovedExecutionInput(
                incident_id=proposal.incident_id,
                action=proposal.action,
                parameters=proposal.parameters.model_dump(mode="json"),
                decision="approved",
                operator_id=self.operator.operator_id,
                expiry=expiry,
                operation_id=proposal.operation_id,
                correlation_id=proposal.correlation_id,
                caller_id="sentinelops-app",
            )
        )
        if registered.get("status") != "success":
            self._proposal = None
            return registered
        self._approval_ref = str(registered["approval_ref"])
        return {
            "status": "approved",
            "incident_id": proposal.incident_id,
            "operation_id": proposal.operation_id,
            "correlation_id": proposal.correlation_id,
        }

    def execute(self) -> dict:
        if self._proposal is None:
            raise RuntimeError("no approved remediation proposal is pending")
        if not self._approval_ref:
            raise RuntimeError("approval is not registered")
        proposal = self._proposal
        return self.mcp.execute_approved_remediation(
            __import__(
                "mcp_servers.server",
                fromlist=["ExecuteApprovedRemediationInput"],
            ).ExecuteApprovedRemediationInput(
                incident_id=proposal.incident_id,
                action=proposal.action,
                parameters=proposal.parameters.model_dump(mode="json"),
                approval_ref=self._approval_ref,
                operator_id=self.operator.operator_id,
                operation_id=proposal.operation_id,
                correlation_id=proposal.correlation_id,
                caller_id="sentinelops-app",
            )
        )
