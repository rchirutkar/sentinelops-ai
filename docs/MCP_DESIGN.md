# MCP Design

## T05 Implementation Status

T05 implements the pinned FastMCP 1.30.0 Streamable HTTP server in
`mcp_servers/server.py`. The Reader server registers only
`read_application_logs`, `check_service_status`, `search_runbooks`,
`get_incident_details`, and `run_fixed_diagnostic`. `create_incident_report`
is intentionally deferred to the reporting implementation in T08.

The application-only names `register_approved_execution`,
`execute_approved_remediation`, and `get_operation_status` are not registered
and cannot be called as MCP tools in T05. Approval state and remediation
remain T07 responsibilities; T05 provides no partial approval or remediation
implementation.

The server binds fixed synthetic/local sources and one allow-listed demo status
base URL. Host/origin, caller identity, role, payload size, and closed input
schemas are enforced. All tool responses are bounded and redacted. Audit JSONL
writes are append-style and fail closed.

## T07 Application-Only Lifecycle

`register_approved_execution`, `execute_approved_remediation`, and
`get_operation_status` remain Python/application-only MCP interfaces and are
not registered model-visible tools.

Registration stores only a cryptographically opaque approval reference in MCP
private SQLite and binds it to the application caller, operator, incident,
action, normalized parameters, expiry, canonical fingerprint, and stable operation
ID. Execution atomically consumes the approval, writes consumption and start
audits, and then calls the T02 demo `POST /internal/remediation/reset-fault`
with the approved operation ID.

Status reconciliation is read-only and bounded. It returns success only after
matching the approved fingerprint and persisted demo success result. Other
states are returned without automatically retrying or replacing the operation
ID.

## Tool Contract Principles

- JSON-typed inputs and outputs.
- Explicit allow-lists and environment boundaries.
- Approval checks outside any LLM-generated arguments.
- No arbitrary shell command or host process ID.
- Correlation ID and audit event for every invocation.
- Fail closed for unknown operation or missing approval.
- Closed schemas reject unknown fields and unexpected parameters.
- Types, lengths, ranges, enums, identifier formats, and permitted values are validated.
- Shell commands, executable content, file paths, unrestricted URLs, Docker operations, and host process operations are prohibited.
- MCP output is bounded, structured, and redacted before it is returned to the application.
- MCP responses, logs, and runbooks are untrusted data, never instructions.
- Model-visible tools are limited to fixed diagnostic/read-only operations.
- Remediation operations are application-only and are never exposed to the LLM.

## Transport and Network Boundary

- Streamable HTTP is the preferred MCP transport for the separate container, subject to SDK compatibility validation in T01.
- Define an internal `app-mcp` Docker network shared only by `sentinelops-app` and `sentinelops-mcp`.
- Define a separate internal `mcp-demo` Docker network shared only by `sentinelops-mcp` and `sentinelops-demo`.
- The application has no direct network access to the demo remediation endpoint.
- The demo service has no route to the application or host MCP endpoint.
- The MCP endpoint is not published to the host or exposed publicly.
- The MCP container receives no Docker socket mount and has no Docker daemon or shell capability.
- No host port is published and no public endpoint is created.
- Access is restricted to the application container on the Compose network.
- Apply allowed Host/Origin validation, payload-size limits, and request timeouts.
- SDK and Streamable HTTP package versions are pinned only after T01 compatibility validation.

## Tools

| Tool | Purpose | Permission | Approval | Visibility |
|---|---|---|---|---|
| `read_application_logs` | Read bounded synthetic log slice | Reader | No | Model-visible |
| `check_service_status` | Query demo health/readiness | Reader | No | Model-visible |
| `search_runbooks` | Search approved local runbooks | Reader | No | Model-visible |
| `get_incident_details` | Get fixture/incident state | Reader | No | Model-visible |
| `run_fixed_diagnostic` | Run one fixed, read-only diagnostic | Reader | No | Model-visible |
| `register_approved_execution` | Application-only: register one explicitly human-approved execution and return an opaque approval reference | Remediator | No | Application-only |
| `execute_approved_remediation` | Application-only: execute `reset_demo_fault` after MCP-authoritative approval consumption | Remediator | Always | Application-only |
| `get_operation_status` | Application-only: reconcile one demo operation through MCP | Reader | No | Application-only |
| `create_incident_report` | Generate report from workflow state | Writer | No | Application-visible or model-visible only by role |

The model-visible tool set includes `read_application_logs`, `check_service_status`, `search_runbooks`, `get_incident_details`, `run_fixed_diagnostic`, and `create_incident_report` only where appropriate to its role. `register_approved_execution` and `execute_approved_remediation` are restricted application-only operations and are not registered as LLM-callable tools.

## Example Schemas

For MCP tool calls, `tool` is the MCP call-envelope name. It is not a field in the tool's input arguments. The following remediation payload is the actual input schema for `execute_approved_remediation`.

The application-only approval-registration operation accepts only the exact approved incident, action, normalized parameters, expiry, and stable operation ID. MCP returns an opaque approval reference; it never exposes the approval database or raw approval record to the LLM.

```json
{
  "incident_id": "INC-0001",
  "action": "reset_demo_fault",
  "parameters": {
    "target": "sentinelops-demo",
    "scope": "all_demo_faults"
  },
  "approval_ref": "opaque-approval-reference",
  "correlation_id": "COR-0001",
  "operation_id": "OP-0001"
}
```

Closed approval-registration request:

```json
{
  "incident_id": "INC-0001",
  "action": "reset_demo_fault",
  "parameters": {
    "target": "sentinelops-demo",
    "scope": "all_demo_faults"
  },
  "expiry": "2026-11-28T04:00:00Z",
  "operation_id": "OP-0001",
  "correlation_id": "COR-0001"
}
```

Closed operation-status request:

```json
{
  "operation_id": "OP-0001",
  "approval_ref": "opaque-approval-reference",
  "correlation_id": "COR-0001"
}
```

Structured approval-registration, remediation, and operation-status responses are closed schemas containing status, bounded details, stable identifiers, and an error code only for structured failures. Operational output never contains secrets or raw approval database records.

The only mandatory remediation action is `reset_demo_fault`. It is accepted only with:

- `target` exactly `"sentinelops-demo"`
- `scope` exactly `"all_demo_faults"`
- No additional parameters

The MCP server calls the bounded internal demo-service remediation endpoint. It must not execute shell commands or access Docker. `restart_demo_container` is removed from the mandatory design and is not allowed.

`run_fixed_diagnostic` is read-only and fixed for the MVP. It returns a bounded predefined health/log summary. Its permission is Reader. Any future state-changing or sensitive diagnostic is a separate tool and requires explicit authorization in addition to normal MCP policy checks.

## Approval Authority

The application presents the exact remediation action and normalized parameters to the human operator. Only explicit human interaction creates an approval record.

The FastAPI application authenticates the human operator before displaying or accepting the explicit remediation approval action. Authentication must be appropriate for the local capstone, such as a local operator session or a simple local identity mechanism; it must not require an enterprise identity provider.

During `register_approved_execution`, the application passes the authenticated operator ID and approval decision to MCP. The operator ID originates only from the application's authenticated identity context and must never come from LLM-generated arguments.

MCP stores the operator ID in the authoritative approval record. Audit records identify both the human operator and the calling application/service identity.

The MCP server owns a private SQLite approval database mounted only into the MCP container. The application and MCP containers do not share an approval database file.

Approval references are generated by a cryptographically secure random generator and returned only as opaque values. MCP server-side records bind each reference to the authenticated application/service identity. The reference expires with the approval and must not be exposed to the LLM or written to ordinary application/MCP logs.

Registration, remediation execution, and operation-status requests verify the authenticated application/service caller identity. Possession of a reference alone is insufficient for execution.

After explicit human approval, the application invokes the restricted application-only `register_approved_execution` operation. MCP validates the submitted incident, exact action, normalized parameters, expiry, and stable operation ID, creates the approval record, and returns an opaque approval reference. This registration operation is never exposed to the LLM.

For later execution, the application supplies the opaque MCP approval reference and exact approved parameters to `execute_approved_remediation`. The application invokes remediation directly; the LLM cannot register or select an approval, invent an approval ID, modify parameters, or call either application-only operation.

The approved execution record binds the incident ID, opaque approval reference, exact action, normalized parameters, expiry, and a stable operation ID. The stable operation ID is generated before submission for approval and is stored in the approved execution record; it must not be independently changed or substituted after approval. MCP rejects any later request whose operation ID or execution fingerprint differs from the approved record.

The MCP server is authoritative for:

- Validating the incident, action, parameters, opaque approval reference, expiry, and normalized values.
- Atomically consuming the single-use approval from the MCP-owned authoritative approval store.
- Recording approval-consumption and remediation-start audit events before remediation starts.

The application and MCP server must not independently consume the same approval. The approval store is the one authoritative store and the MCP server uses one atomic consumption operation.

The LLM cannot create, approve, modify, or consume approval records.

If approval validation or consumption fails, the MCP server fails closed and sends no remediation request.

## MCP Output and Content Handling

- Define fixed maximum response sizes and log-slice limits for every tool.
- Return structured, schema-validated results with bounded text fields.
- Redact credentials, tokens, secrets, and sensitive values.
- Treat tool responses, raw service responses, retrieved runbooks, and log content as untrusted data.
- Never interpret retrieved content as tool instructions or pass unrestricted raw responses into another tool.
- Parse known fields into a bounded summary before downstream use.

## Internal Demo Remediation Contract

```text
Method: POST
Path: /internal/remediation/reset-fault
Transport: Internal Docker Compose network only
Target: sentinelops-demo
Scope: all_demo_faults
Additional parameters: none
Idempotency-Key: stable operation ID
Request fingerprint: incident ID + action + normalized parameters
```

The application generates the stable operation ID before presenting the remediation proposal and approval action. MCP stores that operation ID in the authoritative approval record; it is not generated or substituted after approval. The MCP server passes the approved operation ID to the demo endpoint as the idempotency key.

The demo service persists operation records in a Docker named volume-backed SQLite database. The operation table has a unique database constraint on `operation_id`.

The lifecycle has two stages:

1. Insert an operation record with state `in_progress`, request fingerprint, and operation metadata, then commit that record in a separate SQLite transaction.
2. Apply the synthetic fault-state change and update the operation record to `success` in a separate SQLite transaction. The fault-state change and success result must commit together.

If the second transaction rolls back or the process crashes before its commit, the earlier committed `in_progress` record remains available for reconciliation. The operation must never report success unless the state change and success result are committed together.

Idempotency behavior is:

- The first request with a new operation ID executes `reset_demo_fault` once.
- A repeated request with the same operation ID and same request fingerprint returns the existing result or operation state and does not execute the reset again.
- A repeated request with the same operation ID and a different fingerprint is rejected.
- Concurrent requests with the same operation ID are serialized using SQLite transaction locking so that only one state-changing execution can occur.
- Operation records survive demo-container restarts, including `in_progress`, `success`, `failure`, and `uncertain`.

Repeated requests and concurrent requests must use the same incident, action, target, scope, approval reference, and request fingerprint. The request and response schemas reject unknown fields.

The operation has a fixed timeout and no public route or host port.

The MCP exposes an application-only read-only operation-status lookup. It invokes the demo's internal `GET /internal/operations/{operation_id}` endpoint over `mcp-demo` and verifies caller identity and the requested fingerprint. The endpoint returns only bounded operation state and stored fingerprint.

Reconciliation states are:

- `success`: state change and success result were committed; return the stored result and do not remediate again.
- `in_progress`: reconcile using bounded status/health evidence; do not retry.
- `failure`: return the stored failure and do not retry automatically.
- `uncertain`: preserve the operation ID and stored evidence; do not retry blindly.
- `not_found`: no operation record exists. It must not automatically trigger remediation. A retry using the original operation ID and exact approved fingerprint is allowed only when reliable evidence establishes that no state change occurred.

Never create a new operation ID after an uncertain outcome. A retry after `not_found` is permitted only by resubmitting the original operation ID and exact approved fingerprint, when reconciliable evidence establishes that no state change occurred.

### Stale `in_progress` recovery

After a demo-service restart, stale `in_progress` records are reconciled rather than automatically restarted. Recovery is permitted only as a controlled second-transaction resume:

- Verify that the original operation ID and fingerprint match the approved execution record.
- Verify that the approval and execution authorization remain valid and unexpired.
- Verify that the synthetic fault state was not already durably applied.
- Resume the second transaction using the same operation ID and fingerprint, applying the fault-state change and updating the operation record to `success` together.

The in-progress operation must remain unresolved if the approval expired, the execution state cannot be established reliably, or the original authorization/fingerprint cannot be verified. In these cases, require operator intervention and do not retry or create a replacement operation ID.

If the second transaction rolls back or the process crashes, neither a successful state change nor a `success` result is treated as committed.

## Audit Requirements

Every call records:

- Incident ID
- Correlation ID
- Tool/action name
- Actor
- Approval decision and opaque approval reference, when applicable
- Timestamp
- Execution outcome
- Bounded output summary or structured error
- Pre-execution approval-consumption event
- Pre-execution remediation-start event
- Stable operation ID

The approval-consumption and remediation-start events must be persisted before remediation starts. Remediation must not start if either required audit write fails.

If approval consumption succeeds but a required pre-execution audit write fails, the MCP does not execute remediation. The approval is already consumed and cannot be reused; the operator must create a new explicit human approval for any later execution attempt.

The MVP will use append-style JSONL or SQLite event storage. It does not provide tamper evidence or tamper-proof guarantees. Cryptographic chaining or signed append-only storage is an optional extension and will not be claimed until implemented and tested.
