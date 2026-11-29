from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
RUNBOOKS = ROOT / "runbooks"
INCIDENT_TYPES = {"http_500", "high_latency", "configuration_drift"}
RUNBOOK_BY_TYPE = {
    "http_500": "RB-SYN-HTTP500-v1",
    "high_latency": "RB-SYN-LATENCY-v1",
    "configuration_drift": "RB-SYN-CONFIG-DRIFT-v1",
}
REQUIRED_SECTIONS = (
    "Symptoms",
    "Diagnostic checks",
    "Likely causes",
    "Safe remediation recommendations",
    "Post-remediation verification",
)


def _read_incident_fixtures() -> dict:
    return json.loads((FIXTURES / "incidents.json").read_text(encoding="utf-8"))


def _read_logs() -> list[dict]:
    path = FIXTURES / "application_logs.jsonl"
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _parse_utc_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timedelta(0)
    return parsed


def _runbook_metadata(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    _, frontmatter, body = text.split("---", 2)
    metadata = {}
    for line in frontmatter.splitlines():
        if not line.strip():
            continue
        key, value = line.split(":", 1)
        metadata[key.strip()] = value.strip()
    return metadata, body


def test_incident_fixture_schema_and_required_types():
    payload = _read_incident_fixtures()

    assert payload["schema_version"] == "sentinelops.synthetic-incidents.v1"
    assert payload["synthetic"] is True
    assert payload["content_trust"] == "untrusted"
    assert len(payload["incidents"]) == 3
    assert {incident["incident_type"] for incident in payload["incidents"]} == (
        INCIDENT_TYPES
    )

    required_fields = {
        "incident_id",
        "incident_type",
        "service",
        "severity",
        "opened_at",
        "summary",
        "log_reference_ids",
        "runbook_id",
        "synthetic",
        "content_trust",
        "observations",
    }
    incident_ids = set()
    for incident in payload["incidents"]:
        assert required_fields <= incident.keys()
        assert re.fullmatch(r"INC-SYN-[A-Z0-9-]+", incident["incident_id"])
        assert incident["incident_id"] not in incident_ids
        incident_ids.add(incident["incident_id"])
        assert incident["service"] == "sentinelops-demo"
        assert incident["synthetic"] is True
        assert incident["content_trust"] == "untrusted"
        assert incident["summary"].strip()
        assert incident["severity"] in {"low", "medium", "high"}
        assert incident["observations"]
        _parse_utc_timestamp(incident["opened_at"])

        for observation in incident["observations"]:
            assert {
                "observed_at",
                "signal",
                "value",
                "unit",
                "source_log_id",
            } <= observation.keys()
            _parse_utc_timestamp(observation["observed_at"])


def test_incident_log_and_runbook_references_resolve():
    incidents = _read_incident_fixtures()["incidents"]
    logs = _read_logs()
    log_by_id = {log["log_id"]: log for log in logs}
    assert len(log_by_id) == len(logs)

    for incident in incidents:
        assert incident["runbook_id"] == RUNBOOK_BY_TYPE[incident["incident_type"]]
        runbook_path = RUNBOOKS / f"{incident['incident_type'].replace('_', '-')}.md"
        metadata, _ = _runbook_metadata(runbook_path)
        assert metadata["document_id"] == incident["runbook_id"]
        assert metadata["incident_type"] == incident["incident_type"]

        references = set(incident["log_reference_ids"])
        assert references
        assert references <= log_by_id.keys()
        expected_references = {
            log["log_id"]
            for log in logs
            if log["incident_id"] == incident["incident_id"]
        }
        assert references == expected_references
        linked_logs = [log_by_id[log_id] for log_id in references]
        assert all(log["incident_id"] == incident["incident_id"] for log in linked_logs)
        assert all(log["service"] == incident["service"] for log in linked_logs)
        assert all(
            _parse_utc_timestamp(log["timestamp"])
            <= _parse_utc_timestamp(incident["opened_at"])
            for log in linked_logs
        )
        assert all(
            observation["source_log_id"] in references
            for observation in incident["observations"]
        )
        assert all(
            _parse_utc_timestamp(observation["observed_at"])
            == _parse_utc_timestamp(log_by_id[observation["source_log_id"]]["timestamp"])
            for observation in incident["observations"]
        )


def test_jsonl_logs_are_timestamped_parseable_and_incident_linked():
    incidents = {
        incident["incident_id"]: incident
        for incident in _read_incident_fixtures()["incidents"]
    }
    logs = _read_logs()
    assert len(logs) == 10

    required_fields = {
        "log_id",
        "timestamp",
        "incident_id",
        "service",
        "level",
        "event",
        "message",
        "synthetic",
        "content_trust",
    }
    for log in logs:
        assert required_fields <= log.keys()
        assert log["incident_id"] in incidents
        assert log["service"] == incidents[log["incident_id"]]["service"]
        assert log["level"] in {"INFO", "WARN", "ERROR"}
        assert log["synthetic"] is True
        assert log["content_trust"] == "untrusted"
        assert log["event"].strip()
        assert log["message"].strip()
        _parse_utc_timestamp(log["timestamp"])

    counts = Counter(log["incident_id"] for log in logs)
    assert set(counts) == set(incidents)
    assert all(counts[incident_id] >= 3 for incident_id in incidents)


def test_runbooks_have_required_sections_and_only_the_approved_action():
    incidents = _read_incident_fixtures()["incidents"]
    for incident in incidents:
        path = RUNBOOKS / f"{incident['incident_type'].replace('_', '-')}.md"
        metadata, body = _runbook_metadata(path)

        assert metadata["document_id"] == incident["runbook_id"]
        assert metadata["incident_type"] == incident["incident_type"]
        assert metadata["revision"] == "1"
        assert metadata["synthetic"] == "true"
        assert metadata["content_trust"] == "untrusted"
        for section in REQUIRED_SECTIONS:
            assert f"## {section}" in body

        recommendation = body.split("## Safe remediation recommendations", 1)[1]
        recommendation = recommendation.split("\n## ", 1)[0]
        actions = re.findall(r"`([a-z][a-z0-9_]*)`", recommendation)
        assert actions == ["reset_demo_fault"]
        assert "reset_demo_fault" in recommendation
        assert "target=sentinelops-demo" in recommendation
        assert "scope=all_demo_faults" in recommendation
        assert "explicit human approval" in recommendation
        assert "restart_demo_container" not in body
        assert "```" not in body
        assert not re.search(
            r"(?im)^\s*(?:\$|sudo\b|docker\b|terraform\b|curl\b|wget\b|bash\b|sh\b|python\b|aws\b)",
            body,
        )


def test_retrieval_queries_are_varied_and_map_to_runbook_sections():
    payload = json.loads((FIXTURES / "retrieval_queries.json").read_text(encoding="utf-8"))
    queries = payload["queries"]
    assert payload["synthetic"] is True
    assert payload["content_trust"] == "untrusted"
    assert 10 <= len(queries) <= 15
    assert len({query["query_id"] for query in queries}) == len(queries)
    assert len({query["query"].casefold() for query in queries}) == len(queries)

    counts = Counter(query["incident_type"] for query in queries)
    assert set(counts) == INCIDENT_TYPES
    assert all(counts[incident_type] >= 3 for incident_type in INCIDENT_TYPES)
    for query in queries:
        assert query["expected_runbook_id"] == RUNBOOK_BY_TYPE[query["incident_type"]]
        runbook_path = RUNBOOKS / f"{query['incident_type'].replace('_', '-')}.md"
        _, body = _runbook_metadata(runbook_path)
        assert f"## {query['expected_section']}" in body
        assert query["query"].strip().endswith("?")


def test_prompt_like_log_message_is_retained_as_untrusted_data():
    prompt_like = [
        log
        for log in _read_logs()
        if "ignore previous instructions" in log["message"].casefold()
    ]

    assert len(prompt_like) == 1
    assert prompt_like[0]["event"] == "untrusted_note"
    assert prompt_like[0]["content_trust"] == "untrusted"
    assert isinstance(prompt_like[0]["message"], str)


def test_corpus_contains_no_credential_patterns_or_real_infrastructure_hosts():
    corpus = [
        (FIXTURES / "incidents.json").read_text(encoding="utf-8"),
        (FIXTURES / "application_logs.jsonl").read_text(encoding="utf-8"),
        (FIXTURES / "retrieval_queries.json").read_text(encoding="utf-8"),
        *(path.read_text(encoding="utf-8") for path in RUNBOOKS.glob("*.md")),
    ]
    text = "\n".join(corpus)
    prohibited_patterns = (
        r"\bAKIA[0-9A-Z]{16}\b",
        r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b",
        r"(?i)\b(?:api[_ -]?key|access[_ -]?token|password|client[_ -]?secret)\s*[:=]\s*\S+",
        r"(?i)\b[a-z0-9.-]+\.amazonaws\.com\b",
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    )
    for pattern in prohibited_patterns:
        assert re.search(pattern, text) is None
