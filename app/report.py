from __future__ import annotations

from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field

from agents.orchestrator import IncidentAssessment


INCIDENT_ID_PATTERN = r"^INC-[A-Za-z0-9][A-Za-z0-9._-]{0,60}$"
MAX_REPORT_CHARS = 20_000
SENSITIVE_PATTERNS = (
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~-]+\b"),
    re.compile(r"(?i)(authorization\s*[:=]\s*)[^,\s]+"),
    re.compile(r"(?i)((?:api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*)\S+"),
)


def _redact(text: str) -> str:
    result = text
    for pattern in SENSITIVE_PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    return result[:1000]


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReportEvidence(ClosedModel):
    source_type: Literal[
        "incident",
        "application_log",
        "runbook",
        "mcp_status",
        "mcp_diagnostic",
    ]
    source_id: str = Field(min_length=1, max_length=100)
    timestamp: str | None = Field(default=None, max_length=32)
    excerpt: str = Field(min_length=1, max_length=1000)
    content_trust: Literal["untrusted"]


class IncidentReport(ClosedModel):
    schema_version: Literal["sentinelops.report.v1"]
    incident_id: str = Field(pattern=INCIDENT_ID_PATTERN, max_length=64)
    classification: Literal[
        "http_500",
        "high_latency",
        "configuration_drift",
        "unknown",
    ]
    symptoms: list[str] = Field(min_length=1, max_length=20)
    evidence: list[ReportEvidence] = Field(min_length=1, max_length=20)
    probable_cause: str = Field(min_length=1, max_length=1000)
    recommended_action: Literal["NO_SAFE_ACTION", "reset_demo_fault"]
    human_approval_decision: Literal[
        "approved",
        "rejected",
        "failed",
        "not_requested",
    ]
    execution_outcome: Literal[
        "success",
        "rejected",
        "failed",
        "in_progress",
        "uncertain",
        "not_executed",
    ]
    verification: Literal[
        "verified_success",
        "not_verified",
        "rejected",
        "failed",
    ]
    operation_id: str | None = Field(default=None, max_length=64)
    provider: Literal["ollama", "DETERMINISTIC_FALLBACK"]


def build_incident_report(
    assessment: IncidentAssessment,
    *,
    approval_decision: Literal["approved", "rejected", "failed", "not_requested"],
    execution_outcome: Literal[
        "success",
        "rejected",
        "failed",
        "in_progress",
        "uncertain",
        "not_executed",
    ] = "not_executed",
    verification: Literal[
        "verified_success",
        "not_verified",
        "rejected",
        "failed",
    ] = "not_verified",
    operation_id: str | None = None,
    persisted_success: bool = False,
) -> IncidentReport:
    if execution_outcome == "success" and (
        verification != "verified_success" or not persisted_success
    ):
        raise ValueError("success requires persisted verified operation success")
    evidence = [
        ReportEvidence(
            source_type=item.source_type,
            source_id=item.source_id,
            timestamp=item.timestamp,
            excerpt=_redact(item.excerpt),
            content_trust=item.content_trust,
        )
        for item in assessment.supporting_evidence
    ]
    report = IncidentReport(
        schema_version="sentinelops.report.v1",
        incident_id=assessment.incident_id,
        classification=assessment.classification,
        symptoms=assessment.observed_symptoms,
        evidence=evidence,
        probable_cause=assessment.probable_cause,
        recommended_action=assessment.recommended_action,
        human_approval_decision=approval_decision,
        execution_outcome=execution_outcome,
        verification=verification,
        operation_id=operation_id,
        provider=assessment.provider,
    )
    if len(report.model_dump_json()) > MAX_REPORT_CHARS:
        raise ValueError("incident report exceeds the bounded size")
    return report
