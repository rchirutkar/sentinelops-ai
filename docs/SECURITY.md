# Security

## Trust Boundaries

- User/operator input.
- LLM-generated proposals.
- MCP tool arguments.
- Demo service configuration.
- Audit and report storage.

LLM output is untrusted. MCP validates data and enforces policy outside the model.

## Approval Enforcement

- Every approval record is bound to the exact incident ID, remediation action, complete normalized parameter values, unique internal approval ID, opaque returned approval reference, and expiry timestamp.
- Approval may be issued only through explicit human operator interaction.
- The approved action is single-use and is atomically consumed immediately before remediation execution.
- MCP owns the authoritative approval SQLite database in its own private storage; application and MCP containers do not share a database file.
- Approved execution records bind incident, action, normalized parameters, authenticated approver identity, approval decision, timestamp, expiry, operation ID, and calling application identity.
- Only explicit human approval may trigger the application-only approval-registration operation.
- MCP creates approval records and returns opaque approval references.
- The FastAPI application authenticates the human operator before approval; MCP receives the operator ID and decision only from the application's authenticated identity context.
- MCP stores the operator ID in the approval record. Audit records identify both the operator and the calling application/service.
- Approval references are cryptographically random, expire, are bound server-side to an authenticated application/service identity, and are never written to ordinary logs or exposed to the LLM.
- Caller identity is verified for registration, remediation, and operation-status requests; reference possession alone is insufficient.
- `register_approved_execution` and `execute_approved_remediation` are never LLM-callable.
- The approved execution record binds a stable operation ID to the incident, approval, action, and exact normalized parameters; the operation ID cannot be changed or substituted after approval.
- Validation and consumption must succeed before execution; if either operation fails, remediation fails closed.
- Concurrent replay, reused approvals, expired approvals, mismatched incidents, mismatched actions, and mismatched parameters are rejected.
- The LLM must never create, approve, modify, consume, or infer the validity of approval records.
- The LLM must not call or select `execute_approved_remediation` or invent an approval ID.
- The application invokes remediation directly only after explicit approval and supplies the trusted approval reference and exact parameters.
- `run_fixed_diagnostic` is the fixed read-only diagnostic tool and uses Reader permission.
- The MCP server is the authoritative component for approval validation and atomic consumption in its private approval SQLite database.
- The application and MCP server must not independently consume an approval.
- Approval-consumption and remediation-start audit events must be persisted before execution.

## Strict MCP Tool Validation

Every MCP tool has a strict, closed JSON schema. Implementations must:

- Reject unknown parameters and unexpected fields.
- Validate JSON types, string lengths, numeric ranges, enums, and permitted values.
- Validate incident, action, approval, and correlation identifiers against defined formats.
- Reject arbitrary shell commands, executable content, file paths, unrestricted URLs, and any parameter that is not required by the named operation.
- Reject tool calls that do not pass the policy and approval checks outside the LLM.

No MCP tool provides an arbitrary command, process, host-file, Docker, or network passthrough.
MCP outputs are bounded and redacted, and tool responses plus retrieved content are untrusted data rather than instructions.

## Network and Remediation Boundaries

- The MCP server is accessible only to `sentinelops-app` over the internal Docker Compose network.
- The application and MCP containers share only `app-mcp`; MCP and demo containers share only `mcp-demo`.
- The application cannot directly access the demo remediation endpoint.
- The MCP endpoint and all demo remediation endpoints are not publicly exposed.
- Streamable HTTP has Host/Origin validation, payload-size limits, request timeouts, pinned SDK versions after compatibility validation, and no host port publication.
- Demo remediation is limited to the internal `reset_demo_fault` operation on the bounded FastAPI demo service.
- Container, host process, Docker daemon, and Docker socket access are prohibited.
- Outbound network access is restricted to explicitly required destinations. No unrestricted URL fetching or SSRF-prone destination is accepted.

## Remediation Execution Controls

- Operations have configured execution and verification timeouts.
- Concurrent remediation for the same incident is prohibited.
- An uncertain execution outcome is recorded accurately and is not automatically retried.
- Demo operation records are persisted in restart-persistent SQLite or equivalent storage and reconcile by operation ID.
- Demo SQLite uses a Docker named volume and unique `operation_id` constraint.
- Demo operation creation commits an `in_progress` record first; fault-state and `success` update commit together in a later transaction.
- A crash or rollback before the success transaction leaves the committed `in_progress` record for reconciliation.
- Stale `in_progress` records may only resume the second transaction when operation/fingerprint, approval, and execution authorization are valid. Expiry or uncertain execution state leaves the operation unresolved for operator intervention.
- Concurrent same-ID requests use transaction locking and cannot execute twice.
- Same-ID/same-fingerprint requests return existing state; same-ID/different-fingerprint requests are rejected; concurrent same-ID requests cannot execute twice.
- Stable operation IDs provide idempotency and reconciliation for repeated or uncertain requests.
- The demo-service health and readiness state are verified after remediation.
- Execution and verification failures are recorded as distinct outcomes where possible.

## Threat Considerations

| Threat | Mitigation |
|---|---|
| Prompt injection in logs/runbooks | Quarantine external text, never interpret it as commands |
| Unauthorized remediation | Approval ID, exact allow-list, expiry, correlation ID |
| Arbitrary command execution | Fixed MCP operations; no shell passthrough |
| Container control abuse | No Docker socket mount; demo remediation uses an internal HTTP endpoint |
| Approval replay or parameter tampering | Exact binding, atomic consumption, strict schemas, and concurrent replay tests |
| Public or cross-container abuse | Internal-only MCP and remediation endpoints; restricted outbound access |
| Uncertain remediation outcome | Timeout and no automatic retry; report failed/unknown outcome accurately |
| Secret leakage | Synthetic values; secret scanners; no credentials in docs |
| Audit tampering | MVP append-style storage is for audit completeness, not tamper evidence; hash chaining/signing is deferred |
| Model denial | Deterministic local fallback and time bounds |
| SSRF/network escape | Demo host allow-list and container network boundaries |
| Supply-chain risk | Lock versions; regular dependency review |

## Security Validation

- Test missing, expired, wrong-incident, wrong-action, wrong-parameter, reused, and concurrently replayed approvals.
- Test atomic approval consumption under concurrent requests.
- Test parameter tampering, including extra, missing, altered, and wrong-type values.
- Test exact parameter binding, including unknown parameter rejection.
- Test MCP rejection of unknown tools and extra parameters.
- Test every strict MCP schema against unknown fields, invalid types, lengths, ranges, executable content, file paths, and unrestricted URLs.
- Test MCP and remediation endpoint reachability only on the internal network.
- Test operation timeout and concurrent-remediation locking.
- Test concurrent same-ID requests, crash/restart before commit, crash/restart after commit, and mismatched fingerprints.
- Test uncertain outcome handling and verify that it is never automatically retried.
- Test health/readiness verification after successful and failed remediation.
- Test authorization, policy-validation, approval-validation, and audit-recording failures as fail-safe conditions.
- Search reports/logs for accidental tokens and secret patterns.
- Run static analysis and dependency scan if tools are available locally.

## Fail-Safe Behaviour

Remediation must not execute if any policy validation, approval validation, authorization check, audit recording prerequisite, or approval consumption operation fails. The workflow must preserve the incident evidence and audit the rejection or failure accurately.

## T05 Security Baseline

The T05 implementation adds fixed read-only MCP tools with Pydantic closed
schemas, Reader role visibility, caller/role HTTP headers, 1 MiB payload limits,
1-second fixed demo-status HTTP timeouts, bounded response sizes, secret
redaction, and append-style audit writes that fail closed. The fixed diagnostic
sets `state_changed=false` and exposes no state-changing argument.

Application-only approval and remediation names are absent from every MCP tool
manager. No shell, process, Docker socket, host filesystem passthrough,
arbitrary URL, or arbitrary network destination is implemented. Network
isolation and the complete two-container authorization boundary remain T09
scope and must not be claimed as T05 evidence.

## T07 Human Approval and Remediation

The T07 application presentation service requires an authenticated local operator
identity and creates a stable operation ID before presenting the exact incident,
action, and normalized parameters. Approval and rejection are explicit application
methods; the agent and model cannot call them or supply operator identity.

The MCP container owns a private SQLite approval store. It binds the incident,
action, normalized parameters, canonical fingerprint, expiry, operation ID,
operator ID, application caller, and opaque approval reference. Approval
consumption is atomic and single-use.

Remediation execution is application-only and never registered as an MCP tool.
MCP records consumption and remediation-start audit events before calling the
bounded demo reset endpoint. A required audit-write failure leaves approval
consumed and prevents the remediation request. Uncertain, in-progress, failure,
and mismatch outcomes are reconciled through the same operation ID and
fingerprint without automatic retry or replacement operation-ID generation.

## T08/T09 Integration Boundary

Incident reports redact sensitive evidence and never contain opaque approval
references or internal credentials. Success is permitted only with persisted
verified operation success.

Compose isolates app and demo on separate networks: app and MCP share
`app-mcp`; MCP and demo share `mcp-demo`. MCP and demo have no host-published
ports and MCP has no Docker socket. Host-based header identity remains a local
MVP limitation, not production-grade authentication.

## Audit Records

Audit records must include:

- Incident ID
- Correlation ID
- Operator identity
- Requested action
- Validated parameters
- Approval decision
- Approval consumption result
- Execution start/end timestamps
- Execution outcome
- Verification result

**Audit Write Ordering**

- Before remediation execution, persist the approval-consumption event and remediation-start event successfully.
- If either required pre-execution audit write fails, do not execute remediation.
- If approval consumption occurs before an audit write failure, the approval remains consumed and must not be reused; a new explicit human approval is required for another execution attempt.
- After execution, persist the execution outcome and verification result.
- If post-execution audit persistence fails, do not automatically repeat remediation. Preserve the execution state as uncertain from the audit perspective and surface an explicit audit-storage error for operator review.
- Use stable incident and operation identifiers to support reconciliation.

Secrets and sensitive raw log contents must not be written to audit records. The MVP uses append-style JSONL or SQLite storage for audit completeness only; it is not tamper-proof or tamper-evident unless a concrete mechanism is later implemented and tested.
