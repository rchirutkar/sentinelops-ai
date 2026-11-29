# MCP Servers Documentation

# SentinelOps MCP Server

T05 provides one FastMCP 1.30.0 Streamable HTTP server for bounded read-only
operations. The server is internal-only and has no host port, Docker socket,
shell, process, or arbitrary network capability.

## Model-visible tools

- `read_application_logs`
- `check_service_status`
- `search_runbooks`
- `get_incident_details`
- `run_fixed_diagnostic`

The Writer role and incident-report role are reserved for application/reporting
work in later tasks. T05 does not implement `create_incident_report`.

## Application-only operations

These names are not registered and are never model-callable:

- `register_approved_execution`
- `execute_approved_remediation`
- `get_operation_status`

Approval registration, approval consumption, remediation execution, and
operation reconciliation remain T07 responsibilities. T05 does not add a weaker
or partial approval lifecycle.

## Transport and authorization

Run with the pinned container dependencies:

```sh
docker build --pull=false --file mcp_servers/Dockerfile --target runtime --tag sentinelops-mcp:local .
docker run --rm --network none sentinelops-mcp:local
```

The runtime image binds only within the container. Compose integration and
network isolation are not claimed until T09. MCP requests must use
`X-SentinelOps-Caller-ID` and `X-SentinelOps-Role`; unknown callers, mismatched
roles, oversized payloads, unknown tools, and invalid or oversized arguments
fail closed.

The fixed service URL is allow-listed to `sentinelops-demo`, `127.0.0.1`, or
`localhost`. Retrieved logs, incidents, and runbooks are marked untrusted.
Secrets in returned text and audit summaries are redacted. Audit writes are
append-style and fail closed for MCP calls.
