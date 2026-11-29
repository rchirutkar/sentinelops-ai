# Agent Design

## MVP Agent Set

| Role | Responsibility | Mandatory |
|---|---|---|
| Supervisor | Intake, classify, plan, enforce state transitions, stop unsafe work | Yes |
| Investigation Worker | Monitoring/log/troubleshooting evidence and RAG synthesis | Yes, as one combined capability |
| Reporting | Assemble report, citations, timeline, and audit summary | Yes |

Security and remediation specialist roles may be represented as deterministic policy modules during the MVP. A separate Remediation agent is optional if it improves clarity without adding framework risk.

## State

Use an explicit workflow state object containing:

- Incident ID
- Correlation ID
- Workflow state
- Classification
- Evidence
- Normalized proposed action and parameters
- Stable operation ID
- Approval status
- Opaque approval reference
- Operation status
- Verification result
- Report
- Audit references

The opaque approval reference is application/MCP-only and must never be included in LLM context or model-visible tool arguments. Only application code may pass it to restricted MCP remediation operations.

## Orchestration

The supervisor calls tools only through MCP. Bounded retries apply only to safe read-only operations when MCP or the local service fails transiently. Remediation execution, approval registration, approval consumption, and operation-status reconciliation are not blindly retried after an uncertain outcome. Reconciliation follows the operation-ID and status rules in [MCP Design](MCP_DESIGN.md).

LLM output is advisory, never a direct permission or shell command. Deterministic application code validates and policy-checks all proposed actions.

The LLM provider interface has three implementations: preferred Ollama local inference, explicitly configured hosted free-tier inference, and deterministic fallback. The workflow records whether a real LLM or fallback produced the analysis. Deterministic fallback results must be labeled `DETERMINISTIC_FALLBACK` and must not be represented or summarized as LLM-generated analysis. No provider silently forwards synthetic incident data to a hosted service.

Evidence retains source provenance, including source identifier, timestamp, runbook reference or document section, and bounded excerpt or reference. The reporting role uses that provenance for citations and does not infer provenance for unreferenced tool output.

## LLM Responsibilities and Limits

The LLM may interpret incidents, analyze logs, synthesize runbook context, summarize investigation evidence, recommend remediation, and draft the incident report.

It must not approve or consume approval, bypass MCP permissions, generate unrestricted shell commands, execute remediation, or override deterministic policy or approval checks. All tool execution, approval validation, remediation execution, and health verification remain in application/MCP code.

## Failure Handling

- Invalid tool input: reject and audit.
- MCP unavailable: stop and report `DEGRADED` investigation.
- Retrieval empty: use an explicit no-runbook-found result.
- Model unavailable: use a clearly labeled `DETERMINISTIC_FALLBACK` classification/retrieval/report result.
- Operator rejection: terminal `REJECTED`; no remediation is executed.
- Policy or authorization denial: terminal `DENIED`; no remediation is executed.
- Uncertain remediation or reconciliation outcome: terminal `UNCERTAIN`; use the existing operation-status reconciliation rules and do not create or retry with a new operation ID.

## T06 MVP Orchestrator

T06 implements one application-side investigation capability rather than a
multi-agent framework. It accepts a known synthetic incident ID, validates it,
and uses at most five bounded read-only MCP calls:
`get_incident_details`, `read_application_logs`, `search_runbooks`,
`check_service_status`, and `run_fixed_diagnostic`.

The orchestrator also uses the existing local RAG index for cited runbook
passages. It marks retrieved evidence as untrusted, redacts sensitive text,
caps tool calls and workflow duration, and rejects unknown application-only or
arbitrary tool names.

The provider interface has an explicitly configured Ollama implementation and
an explicitly enabled deterministic fallback implementation. No hosted provider
is silently selected. Provider and fallback provenance are retained in the
structured assessment.
