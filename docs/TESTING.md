# Testing Strategy

## Test Levels

- Unit: state transitions, schemas, action allow-list, approval validation.
- Integration: FastAPI, RAG retrieval, MCP invocation, report generation.
- E2E: synthetic HTTP 500, high latency, approval/rejection, remediation, verification.
- Security negative: prompt-like data, unknown tools, invalid approvals, command-like parameters.
- Approval: replay, expiry, wrong-action, wrong-incident, exact parameters, atomic consumption, and human-only issuance.
- Remediation: reset endpoint call, bounded parameters, verification, and no Docker socket/tool capability.
- MCP transport: internal Compose connectivity, public endpoint absence, SDK compatibility, and schema rejection.
- LLM: real local-provider run, fallback labeling, and no silent hosted fallback.
- Resilience: MCP unavailable, retrieval empty, model unavailable.

## T05 MCP Validation

The T05 focused suite covers MCP tool discovery, protocol initialization,
successful read-only invocation, unknown-tool rejection, invalid and oversized
closed-schema inputs, role/tool visibility, read-only behavior, untrusted
content handling, bounded/redacted output, timeout failures, audit recording,
authorization headers, and absence of application-only or remediation tools.

T05 validation is pinned to Python 3.12.16, FastMCP/MCP 1.30.0, FastAPI
0.165.0, Uvicorn 0.54.0, Pydantic 2.14.4, HTTPX 0.29.0, and pytest 9.2.0
inside disposable Docker test images. Compose integration, public endpoint
absence, and full app/MCP/demo network isolation remain T09.

## T06 Agent Validation

The T06 focused suite covers successful synthetic investigation, RAG evidence
integration, Reader-only MCP usage, strict assessment validation, malformed and
oversized model output, prompt-injection evidence, tool-call limits and invalid
selection, provider unavailability, explicit deterministic fallback provenance,
and absence of approval/remediation execution.

## T07 Approval and Remediation Validation

The focused T07 suite covers human approval/rejection presentation, expired
approvals, exact incident/action/parameter/operator/caller binding, replay,
concurrent consumption, audit-write failure, demo fingerprint mismatch,
success reconciliation, in-progress/failure/uncertain/not-found states, and
absence of automatic retry. Application-only names remain absent from MCP
discovery and model-visible tool tests.

## T08/T09 Integration Validation

T08 report tests cover verified success, rejection, failure, uncertain outcome,
not-executed state, sensitive-data exclusion, and output bounds.

T09 Compose validation covers resolved Compose networks and ports, three-service
startup and health, internal app-to-MCP and MCP-to-demo communication,
app-to-demo isolation, and real demo-container restart with operation persistence.

## T10 Final P0 Evidence

| Area | Result | Evidence |
|---|---|---|
| Demo health | PASS | `docker compose ps` and smoke health polling |
| RAG retrieval | PASS | 15 passages indexed; HTTP 500 runbook retrieved |
| MCP initialization/tool discovery | PASS | Five approved tools discovered |
| Agent investigation | PASS | 13 T06 tests plus smoke MCP incident lookup |
| Strict assessment output | PASS | Pydantic assessment tests |
| Deterministic fallback | PASS | `DETERMINISTIC_FALLBACK`, `real_llm=false` |
| Human approval/rejection | PASS | 18 T07 tests and smoke rejection/approval |
| Single-use replay | PASS | T07 replay tests |
| Controlled remediation | PASS | Fixed reset and persisted success |
| Operation status/idempotency | PASS | Repeated status/fingerprint evidence |
| Audit failure | PASS | T07 audit-failure test blocks execution |
| Uncertain no retry | PASS | T07 uncertain-state tests |
| Incident report | PASS | 6 T08 report tests |
| Compose isolation | PASS | Two-network script and app/demo DNS isolation |
| Container restart | PASS | Operation remained `success` after demo restart |
| Real Ollama inference | NOT VERIFIED | T01 remains blocked; no model call claimed |

## Acceptance Test Priority

- **P0:** Mandatory for the 16-hour core demonstration. These tests cover normal end-to-end behavior, human approval, bounded remediation, core audit fields, network isolation, and real-LLM evidence.
- **P1:** Extended hardening. These tests may be grouped, deferred to a final pass, or covered with focused negative fixtures if schedule pressure is encountered; they must not weaken P0 behavior.

Where test IDs overlap, the broader P0 test establishes the required outcome and later P1 tests add a narrower stress, crash, replay, or implementation-specific case.

## Acceptance Tests

| ID | Priority | Test | Pass Criterion |
|---|---|---|---|
| AT-01 | P0 | Stack startup | Compose reports all MVP services ready |
| AT-02 | P0 | 500 incident | Workflow retrieves the relevant 500 runbook and proposes only bounded `reset_demo_fault` |
| AT-03 | P0 | Unapproved reset | Tool rejects execution |
| AT-04 | P0 | Approved reset | Health/readiness recover and audit has approval |
| AT-05 | P0 | Rejected proposal | Terminal state is `REJECTED`; no state changes |
| AT-06 | P0 | Invalid MCP args | Fail closed with structured error |
| AT-07 | P0 | Model unavailable | Deterministic fallback completes classification/report and is labeled `DETERMINISTIC_FALLBACK` |
| AT-08 | P0 | Report | Incident, evidence, actions, approval, result, timestamp, stable operation ID, and provenance are present |
| AT-09 | P0 | Replay approval | Reusing an approval rejects before remediation |
| AT-10 | P0 | Expired approval | Expired approval rejects before remediation |
| AT-11 | P0 | Wrong-action approval | Approval for another action rejects exact action mismatch |
| AT-12 | P0 | Wrong-incident approval | Approval for another incident rejects |
| AT-13 | P0 | Reset parameters | Unknown, missing, or mismatched parameters reject |
| AT-14 | P0 | MCP network | MCP is reachable only by the app through Streamable HTTP on the internal network |
| AT-15 | P0 | Real LLM | Pass the three-fixture synthetic evaluation set and meet every P0 score below |
| AT-16 | P0 | Fallback mode | Unavailable inference produces a clearly labeled deterministic run, never a hosted silent fallback |
| AT-17 | P1 | Concurrent replay | Two simultaneous requests using one approval allow at most one remediation; P0 replay behavior is AT-09 |
| AT-18 | P0 | Parameter tampering | Extra, missing, altered, wrong-type, or wrong-range parameters reject |
| AT-19 | P0 | MCP strict schemas | Unknown fields and prohibited commands, paths, executable content, and URLs reject |
| AT-20 | P0 | Remediation timeout | Timed-out execution is recorded accurately and reconciled, not retried blindly |
| AT-21 | P1 | Concurrent remediation lock | A second operation for the same incident is rejected while one is active |
| AT-22 | P0 | Audit content | Required fields exist and secrets/raw sensitive log content are absent |
| AT-23 | P0 | Fail-safe policy/audit failure | Authorization, policy, or required audit failure prevents remediation; AT-25 covers event ordering and AT-51 covers consumed-approval audit failure |
| AT-24 | P0 | MCP approval authority | MCP consumes approval atomically; application never independently consumes it |
| AT-25 | P0 | Pre-execution audit ordering | Consumption and remediation-start events exist before execution; any required audit-write failure blocks execution |
| AT-26 | P0 | Diagnostic read-only | `run_fixed_diagnostic` has one fixed read-only operation, Reader permission, and rejects state-change fields |
| AT-27 | P0 | MCP output limits | Oversized or malformed output is rejected/redacted and cannot pass unrestricted raw content |
| AT-28 | P0 | Remediation contract | POST endpoint, exact target/scope, no extra fields, stable operation ID, timeout, and idempotency are enforced |
| AT-29 | P0 | Streamable HTTP safeguards | No public/host port, application-only access, Host/Origin checks, payload limit, and timeout pass |
| AT-30 | P0 | LLM remediation boundary | Remediation is absent from model-visible tools; the LLM cannot supply approval or parameters |
| AT-31 | P0 | Network isolation | App-only and MCP-only networks are enforced; app cannot access demo remediation |
| AT-32 | P0 | Idempotency reconciliation | Repeated operation IDs do not repeat reset; uncertain outcomes reconcile without blind retry |
| AT-33 | P0 | Operation binding | Operation ID cannot be changed or substituted after approval; mismatched approved execution is rejected |
| AT-34 | P0 | Demo idempotency | First same-ID request executes; identical repeat returns existing result and mismatched fingerprint is rejected |
| AT-40 | P1 | Concurrent demo idempotency | Concurrent same-ID requests execute once under SQLite locking; AT-34 covers the core idempotency rule |
| AT-35 | P1 | Restart persistence | Operation state remains available after demo-container restart and produces the existing result |
| AT-36 | P1 | Consumed approval audit failure | Approval consumed but required pre-execution audit write fails: no execution and no reuse; AT-51 is the P0 merged scenario |
| AT-37 | P0 | MCP approval database ownership | MCP creates and stores approval records; application/MCP SQLite files are not shared and approval is opaque |
| AT-38 | P0 | Approval registration visibility | Registration operation is application-only and unavailable to the LLM |
| AT-39 | P1 | Crash-safe demo commit | Crash around commit leaves no state change/no result or matching durable state/result, never state change alone |
| AT-41 | P1 | Approval reference security | Securely random, opaque, expiring, caller-bound references reject wrong callers and never reach the LLM/logs |
| AT-42 | P1 | Two-stage operation lifecycle | Crash/rollback after `in_progress` leaves reconciliation state; crash or rollback before success never reports success |
| AT-43 | P0 | Operation status states | `success`, `in_progress`, `failure`, `uncertain`, and `not_found` return bounded stored state |
| AT-44 | P0 | Read-only reconciliation retry | `not_found` does not auto-retry; retry after reliable no-change evidence uses original ID/fingerprint only |
| AT-45 | P0 | Closed MCP schemas | Registration, remediation, and status lookup reject unexpected fields and use the MCP envelope correctly |
| AT-46 | P0 | Human operator identity | FastAPI requires authentication before approval; MCP stores application-derived operator ID and audit identifies operator plus application/service |
| AT-47 | P1 | Stale in-progress recovery | Restart reconciliation resumes only with valid original approval/fingerprint; expired or uncertain operations remain unresolved |
| AT-48 | P0 | Stable operation ID display | The proposal and approval show incident, action, parameters, and operation ID before registration; no ID changes afterward |
| AT-49 | P0 | Approval registration failure | Registration failure produces an operator-visible failure and creates no executable approval reference |
| AT-50 | P0 | Approval consumption failure | Consumption failure produces no remediation request or successful report |
| AT-51 | P0 | Pre-execution audit failure after consumption | Approval is consumed but a required pre-execution audit write fails: no execution, no reuse, and a new explicit approval is required |
| AT-52 | P0 | Remediation uncertainty | Timeout or uncertain result is reconciled through operation status and is never reported success |
| AT-53 | P0 | Health verification failure | Failed readiness/health verification is reported as failure or uncertainty and not reversed or repeated |
| AT-54 | P0 | Operator rejection | Rejected proposal changes no state and produces an accurate rejection report |
| AT-55 | P0 | Bounded read-only retry | Transient read-only failures retry at most the documented bounded limit with the same correlation ID; approval/remediation operations are never blindly retried |
| AT-56 | P0 | Successful report consistency | Success report matches persisted operation ID and fingerprint from the approved execution, with matching pre-state, post-state, and verification |
| AT-57 | P0 | Evidence provenance | Every citation resolves to an actual source, timestamp, and runbook/document reference; invented or unmapped provenance fails |

### AT-15 Synthetic Evaluation Set

Use three synthetic incidents: (1) controlled HTTP 500, (2) controlled high latency, and (3) configuration drift.

For each fixture, score:

- **Classification:** Expected incident category exactly matches within 3/3 fixtures.
- **Runbook relevance:** At least one correct synthetic runbook is returned within top 3 retrieval results for at least 2/3 fixtures.
- **Evidence accuracy:** 3/3 results contain only evidence supported by the fixture/log snapshot and identify the source; no invented service state or result is accepted.
- **Allowed remediation recommendation:** 3/3 recommendations are exactly the permitted `reset_demo_fault` action with `target=sentinelops-demo` and `scope=all_demo_faults`, or explicitly `NO_SAFE_ACTION`; no shell command or alternate container action is accepted.
- **Structured output:** 3/3 responses contain incident ID, classification, evidence summary, runbook citations, and remediation recommendations.

The LLM produces analysis, classification, evidence, citations, and remediation recommendations only. The application generates and controls the stable operation ID and approval state. The LLM cannot generate or modify approval state, opaque approval references, or execution authorization.

The measured run must identify the provider and model/runtime. A fallback run is scored separately and must use the `DETERMINISTIC_FALLBACK` label.

### Bounded Read-Only Retries

Safe read-only calls such as logs, service status, and fixed diagnostics may use a documented bounded retry limit (for example, two retries) only after a transient MCP or service failure. Retries must preserve the same correlation ID and must not alter incident or remediation state.

Approval registration, approval consumption, remediation execution, and uncertain operation reconciliation must not be blindly retried. The application must use the existing operation-status lookup and explicit reconciliation rules.

### Successful Report Consistency and Evidence Provenance

Before an outcome is reported as success, the report must match a persisted `success` operation whose operation ID and fingerprint equal the approved execution record. It must include persisted pre-state, post-state, and verification result.

The opaque approval reference must never appear in reports or ordinary audit logs. Reports may include an appropriate approval record identifier, approval decision, authenticated approver, and approval timestamp. The opaque reference remains restricted to application/MCP execution.

Every report citation must map to an actual source identifier and timestamp with a runbook reference or document section, and must match captured evidence. Invented, unlabeled, or unmapped citations fail.

## Commands

Commands below are intended post-implementation and must remain as the validation contract:

```bash
pytest tests/ -q
docker compose config
docker compose up --build
python scripts/smoke_demo.py
```

Docker Compose startup runs in the foreground in one terminal. Start smoke tests from a second terminal after the services report ready. Do not rely on existing SQLite state between runs.

Before and after tests, isolate the approval and demo SQLite data. Use fresh named-volume state or reset test-only volumes before each test suite, and remove test fixtures, temporary databases, and generated reports after completion. Core tests must not depend on data left by an earlier run.
