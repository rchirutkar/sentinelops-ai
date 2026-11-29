# Workflows

## Incident Investigation

```mermaid
sequenceDiagram
  participant O as Operator
  participant S as Supervisor
  participant R as RAG
  participant M as MCP
  participant D as Demo

  O->>S: Submit synthetic incident
  S->>S: Validate and classify
  S->>M: Read logs/status
  M->>D: Bounded diagnostic
  S->>R: Search runbooks
  R-->>S: Ranked cited runbooks
  S-->>O: Evidence and remediation proposal
  S->>S: Generate stable operation ID before proposal
  S-->>O: Display incident ID, exact action, normalized parameters and operation ID
  O->>S: Explicitly approve or reject the exact execution
  alt Approved
    S->>M: Register approved execution through application-only restricted operation
    alt Registration succeeds
      M-->>S: Opaque approval reference
      S->>M: Direct application-only remediation request with approval reference and operation ID
      M->>M: Validate and atomically consume approval
      alt Consumption succeeds
        M->>M: Persist consumption and remediation-start audits
        alt Audit persistence succeeds
          M->>D: POST reset-fault contract with idempotency key
          D-->>M: Structured success/failure or timeout
          alt Remediation result succeeds
            S->>M: Check demo health/readiness
            alt Health verification succeeds
              S-->>O: Success report with pre-state and post-state
            else Health verification fails
              S-->>O: Failure or uncertainty report; reconcile via operation status
            end
          else Remediation times out or is uncertain
            S->>M: Lookup operation status
            M->>D: GET bounded operation status
            D-->>M: Success, in-progress, failure, uncertain or not-found
            S-->>O: Operator-visible reconciled outcome
          end
        else Pre-execution audit persistence fails
          M-->>S: No execution; approval remains consumed
          S-->>O: Failure report; require new explicit approval
        end
      else Approval consumption fails
        M-->>S: Rejection/failure; no remediation
        S-->>O: Operator-visible failure report
      end
    else Approval registration fails
      M-->>S: Registration failure; no approval reference
      S-->>O: Operator-visible failure report
    end
  else Rejected
    S-->>O: Explicit rejection report; no remediation
  end
```

## Human Approval

The approval record is bound to:

- Incident ID
- Exact action name
- Exact normalized parameters
- Authenticated approver identity
- Approval decision
- Timestamp and expiry
- Stable operation ID
- Calling application/service identity

Approval is issued only through explicit human interaction. LLM output cannot authorize or consume approval. The approval is single-use and atomically consumed immediately before remediation execution.

The application generates the stable operation ID before presenting the remediation proposal. The operator sees the incident ID, exact action, normalized parameters, and stable operation ID. The operator approves or rejects that exact execution.

After explicit approval, the application calls the restricted application-only MCP approval-registration operation. MCP owns the authoritative approval SQLite database, stores the complete approved execution record, and returns an opaque approval reference. The application and MCP containers do not share a database file.

The application authenticates the human operator before showing the approval action. Registration sends the authenticated operator ID and approval decision to MCP; MCP stores that operator ID in the approval record. The operator identity and calling application/service identity are both included in audit events. Operator identity is never sourced from LLM output.

The MCP server is authoritative for validating and atomically consuming the approval. The application does not create, store, or consume approval state independently.

The application directly invokes `execute_approved_remediation` after approval. The LLM only receives model-visible diagnostic/report tools and cannot supply or modify the opaque approval reference or parameters.

The approved execution record includes the incident, exact action, normalized parameters, authenticated approver identity, approval decision, timestamp and expiry, stable operation ID, and calling application/service identity. It cannot be changed or substituted after approval.

Replay, expiry, wrong-action, wrong-incident, wrong-parameter, and reused approvals must be rejected. Rejected and expired approvals cannot execute remediation. Approval consumption is atomic and precedes remediation execution.

## Remediation Safety

- Allow-list only `reset_demo_fault`.
- Allow exact parameters `target=sentinelops-demo` and `scope=all_demo_faults`.
- Validate the demo target.
- Call the bounded internal demo-service remediation endpoint.
- Do not use shell commands or Docker socket access.
- Record pre-state.
- Apply operation.
- Run health/readiness verification.
- Record the post-state and verification result.
- Do not imply that a generic rollback engine exists.
- If verification fails, report failure or uncertainty and reconcile; do not automatically reverse or repeat remediation.
- Enforce operation and verification timeouts.
- Prevent concurrent remediation for the same incident.
- Do not retry automatically if execution outcome is uncertain.
- Generate the stable operation ID before presenting the proposal and pass that approved ID as the endpoint idempotency key.
- Repeated requests for the same operation ID must not repeat the state-changing operation.
- Reconcile uncertain results through bounded status/health evidence and stable operation identifiers, not blind retry.
- Persist demo operation records in SQLite or equivalent restart-persistent storage.
- Mount demo SQLite on a Docker named volume and enforce a unique `operation_id`.
- Use two demo transactions: first insert/commit `in_progress`, then commit fault-state plus `success` together.
- Reconcile `success`, `in_progress`, `failure`, `uncertain`, and `not_found` states through the read-only operation-status endpoint.

## T06 Investigation Boundary

T06 completes evidence collection and assessment only. It calls only
`get_incident_details`, `read_application_logs`, `search_runbooks`,
`check_service_status`, and `run_fixed_diagnostic`.

It does not generate or accept approval, register approved execution,
execute remediation, reconcile an operation, or emit an approval reference.
The assessment may recommend `NO_SAFE_ACTION` or the fixed
`reset_demo_fault` action as advice, but only a later authenticated human
approval and application/T07 remediation lifecycle may execute it.

## T07 Approval and Remediation Lifecycle

The application presents the exact incident, action, parameters, and stable
operation ID to an authenticated local operator. Rejecting creates no approval.
Approving calls MCP's application-only registration interface, never an
model-visible tool.

MCP stores the private approval record and returns an opaque reference only to
application code. Direct execution supplies the reference, exact binding, and
authenticated operator/caller context. MCP atomically consumes the approval,
persists consumption and remediation-start audit events, and then calls the
fixed T02 demo endpoint.

Success is reported only from matching persisted demo success and fingerprint
status evidence. No uncertain, failure, in-progress, or not-found state creates
a replacement operation ID or retries automatically.
- Do not retry `not_found` unless reliable evidence establishes no state change; then reuse the original operation ID and exact fingerprint.
- Serialize concurrent same-ID requests with database transaction locking.
- The demo executes once for a new operation ID, returns existing state for an identical repeated request, rejects mismatched parameters, and locks concurrent same-ID requests.
- If pre-execution audit persistence fails after approval consumption, no remediation executes and a new explicit human approval is required.
- After restart, reconcile stale `in_progress` records without creating a new operation ID. Resume the second transaction only if the original approval and authorization remain valid; otherwise leave it unresolved for operator intervention.
- Record execution and verification failures accurately.
