# Architecture

## Logical Architecture

```mermaid
flowchart LR
  User[Operator] --> API[SentinelOps App Container]
  API --> Supervisor[Supervisor Agent]
  API --> Provider[LLM Provider Interface]
  Provider --> Local[Ollama: Optional Local Runtime]
  Provider --> Hosted[Hosted Provider: Explicit Opt-in]
  Provider --> Fallback[Deterministic Fallback]
  Supervisor --> Troubleshooting[Troubleshooting / Monitoring]
  Supervisor --> Reporting[Reporting]
  Troubleshooting --> RAG[Local RAG Library]
  Troubleshooting --> MCP[MCP Server]
  RAG --> Runbooks[(Local Runbook Files)]
  MCP --> Demo[SentinelOps Demo Service]
  MCP --> Logs[(Synthetic Logs)]
  MCP --> Audit[(Audit Store)]
  Reporting --> Reports[(Reports)]
  User --> Approval[Human Approval]
  Approval --> API
  MCP -->|approved bounded remediation| Demo
```

## Components

- **Demo API:** dedicated FastAPI service with health, readiness, business, and bounded fault endpoints.
- **SentinelOps Application:** one FastAPI process/container combining the orchestrator API, supervisor/workflow, investigation/reporting logic, and local RAG library. It is not implemented as separate agent containers.
- **Supervisor Agent:** accepts incidents, delegates focused work, and stops on uncertain or unsafe results.
- **Troubleshooting Capability:** combines MCP evidence and RAG retrieval; can be implemented by one agent in the two-day baseline.
- **Reporting Capability:** creates structured report and audit summary.
- **RAG**: an in-process local retrieval library using SQLite FTS5/BM25 and Markdown runbooks, with source citations. Retrieval failures must be reported explicitly; deterministic fallback applies to the LLM provider, not as a substitute for successful RAG retrieval.
- **MCP Server:** exposes only allow-listed tools over Streamable HTTP inside the Compose network, with typed inputs, permission checks, and audit wrappers.
- **LLM provider interface:** separate local, optional hosted, and deterministic implementations. The real-LLM path is mandatory to demonstrate for the capstone; inference availability is not assumed.

The planned smallest practical implementation uses a supervisor plus one investigation worker and one reporting capability. Separate monitoring, log, security, and remediation agent processes are not required.

## Deployment

The minimum Docker Compose stack has three containers:

1. `sentinelops-app`: FastAPI orchestrator/API, workflow, reporting, and RAG library.
2. `sentinelops-demo`: the separate FastAPI demo service.
3. `sentinelops-mcp`: the single MCP server exposing the allow-listed tools.

The MCP and demo services do not share application containers or host ports. The application and MCP containers share only `app-mcp`, while MCP and the demo share only `mcp-demo`.

RAG storage is a local file or in-process store mounted into `sentinelops-app`; no standalone vector database container is required. Synthetic logs, reports, and audit events use local volumes or files.

Ollama is the preferred optional local runtime and may run as a fourth service or on the host; it is not required merely to provide deterministic fallback infrastructure. Prefer a Qwen 2.5 quantized model candidate, starting with 0.5B and evaluating 1.5B. The mandatory capstone workflow must demonstrate a successful real-LLM result through Ollama or an explicitly configured hosted provider. A provider is never silently selected or silently switched; fallback runs must be explicitly labeled.

The Compose network boundary has two internal networks: `app-mcp` is shared only by the application and MCP containers, and `mcp-demo` is shared only by the MCP and demo containers. The application cannot reach the demo remediation endpoint directly. MCP or demo endpoints have no host port publication.

The MCP container owns a private approval SQLite database. The demo container owns a private operation SQLite database through a Docker named volume for operation and synthetic fault-state storage. Application, MCP, and demo containers do not share these SQLite database files.

## State and Failure Handling

Workflow states: `RECEIVED -> CLASSIFIED -> INVESTIGATING -> AWAITING_APPROVAL -> REMEDIATING -> VERIFYING -> REPORTED`. Terminal states include `REJECTED`, `DENIED`, `DEGRADED`, `UNCERTAIN`, `FAILED`, and `NO_SAFE_ACTION`.

Operation states are separate from workflow states. Demo operation lifecycle states are `success`, `in_progress`, `failure`, `uncertain`, and `not_found`. They are reconciled through the read-only operation-status path and must not be reused as workflow state labels.

Failures stop retries after a configured bound, preserve the last evidence, create an audit event, and allow no automatic consequential operation.

## T08/T09 Integration

T08 adds a bounded Pydantic report model that combines the T06 assessment,
T07 human decision, operation outcome, and verification state. Successful
reports require persisted verified success; rejected and uncertain outcomes
remain explicitly distinguished.

T09 uses `compose.yaml` with `app-mcp` shared by app/MCP and `mcp-demo`
shared by MCP/demo. MCP and demo remediation endpoints have no host port.
The app publishes only loopback port 8080 in the declared Compose config;
actual host-binding availability is environment-dependent and was not fully
verified by the container probe. MCP and demo are non-root/read-only with
dropped capabilities and named SQLite volumes.
