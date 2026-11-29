from __future__ import annotations

import pytest

from app.report import build_incident_report
from agents.orchestrator import EvidenceSource, IncidentAssessment


def assessment() -> IncidentAssessment:
    return IncidentAssessment(
        schema_version="sentinelops.assessment.v1",
        incident_id="INC-SYN-HTTP500-001",
        classification="http_500",
        observed_symptoms=["business_http_status=500 status_code"],
        supporting_evidence=[
            EvidenceSource(
                source_type="application_log",
                source_id="LOG-SYN-HTTP500-001",
                timestamp="2026-11-28T12:05:01Z",
                excerpt="Synthetic HTTP 500 evidence.",
                content_trust="untrusted",
            )
        ],
        probable_cause="Assessment: synthetic HTTP 500 fault evidence.",
        runbook_guidance=[],
        recommended_action="reset_demo_fault",
        verification_steps=["Verify readiness."],
        confidence=0.8,
        limitations=["Synthetic evidence."],
        provider="DETERMINISTIC_FALLBACK",
        real_llm=False,
    )


def test_report_success_requires_persisted_verified_success():
    report = build_incident_report(
        assessment(),
        approval_decision="approved",
        execution_outcome="success",
        verification="verified_success",
        operation_id="OP-T08-001",
        persisted_success=True,
    )
    assert report.execution_outcome == "success"
    assert report.verification == "verified_success"
    assert "approval_ref" not in report.model_dump_json()

    with pytest.raises(ValueError, match="persisted verified"):
        build_incident_report(
            assessment(),
            approval_decision="approved",
            execution_outcome="success",
            verification="verified_success",
            operation_id="OP-T08-001",
            persisted_success=False,
        )


@pytest.mark.parametrize(
    ("approval", "outcome", "verification"),
    [
        ("rejected", "rejected", "rejected"),
        ("failed", "failed", "failed"),
        ("approved", "uncertain", "not_verified"),
        ("not_requested", "not_executed", "not_verified"),
    ],
)
def test_report_distinguishes_terminal_outcomes(approval, outcome, verification):
    report = build_incident_report(
        assessment(),
        approval_decision=approval,
        execution_outcome=outcome,
        verification=verification,
        operation_id=None,
    )
    assert report.human_approval_decision == approval
    assert report.execution_outcome == outcome
    assert report.verification == verification


def test_report_excludes_sensitive_and_oversized_text():
    item = assessment()
    item.supporting_evidence[0].excerpt = (
        "Authorization: Bearer abc123 password=secret"
    )
    report = build_incident_report(
        item,
        approval_decision="approved",
        execution_outcome="not_executed",
    )
    encoded = report.model_dump_json()
    assert "abc123" not in encoded
    assert "password=" not in encoded
    assert len(encoded) <= 20_000
