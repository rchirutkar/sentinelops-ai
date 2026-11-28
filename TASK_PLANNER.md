# Task Planner

Status values: BLOCKED, READY, IN_PROGRESS, DONE. No implementation task is started in this documentation phase.

Mandatory implementation and validation tasks total exactly **16 hours**. Optional extensions are excluded.

`M1 approval` means the M1 Documentation Baseline milestone has been reviewed and explicitly approved to begin implementation. It does not authorize Git operations, infrastructure deployment, package installation, or model downloads by itself; those actions begin only within the approved implementation task.

Task sequencing follows M1 -> M2 -> M3 -> M4 -> M5 -> M6: T01 establishes implementation compatibility, T02-T05 build the demo and MCP foundations, T06-T08 implement the workflow and approved execution, T09 integrates the stack, and T10-T11 validate and demonstrate it.

| ID | Priority | Task | Effort | Dependencies | Affected Modules | Acceptance Criteria | Validation | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| T01 | P0 | Validate pinned Python/dependencies, MCP SDK/Streamable HTTP compatibility, and local-LLM viability | 1.5h | M1 approval | app/, Docker, mcp_servers/, docs | Evaluate Python 3.12 as the primary candidate and Python 3.13 as the fallback. Select the version only after pinned dependency imports, container-smoke checks, and MCP SDK/Streamable HTTP compatibility tests pass. Ollama loads one 0.5B or 1.5B candidate and produces a bounded synthetic response without assuming GPU acceleration. Model tuning is out of scope. | `docker build`; package/SDK import and transport smoke tests; Ollama load/inference smoke test | DONE | T01 evidence: Python 3.12.16 and 3.13.18 both pass FastAPI 0.165.0, Uvicorn 0.54.0, Pydantic 2.14.4, HTTPX 0.29.0, MCP 2.3.0 import smoke, and pytest 9.2.0 imports. MCP 2.3.0 is incompatible with the FastMCP API; MCP 1.30.0 passes FastMCP/`streamable_http_app` import and ASGI app creation. Ollama 0.40.19 loaded Qwen 2.5 0.5B (397 MB) and 1.5B (986 MB). 0.5B inference took 36,665 ms with 2.9 GiB available after; 1.5B took 154,890 ms with 2.6 GiB available after. 0.5B is the better measured initial candidate, but its smoke latency exceeds the 30-second nominal target; full AT-15 quality measurement remains later. |
| T02 | P0 | Implement the demo FastAPI service | 2h | T01 | app/, demo_service/ | Health, readiness, business API, bounded faults | `pytest tests/test_demo_service.py` | BLOCKED | Test report |
| T03 | P0 | Create synthetic fixtures and runbooks | 1h | T02 | rag/, demo_service/ | 500, latency, and configuration fixtures exist | Fixture and runbook validation | BLOCKED | Fixture and runbook checks |
| T04 | P0 | Implement minimal local RAG ingestion and retrieval | 1.5h | T01, T03 | rag/, docs/ | Relevant runbook appears in top retrieval results with citation | `pytest tests/test_rag.py`; retrieval metrics | BLOCKED | Recall and latency metrics |
| T05 | P0 | Implement the MCP server, transport, schemas, allow-list, read-only tools, validation, and audit foundation | 1.5h | T02 | mcp_servers/ | One Streamable HTTP MCP server is restricted to `app-mcp`; fixed read-only diagnostics and read tools are typed and allow-listed; closed schemas reject unknown fields and prohibited inputs; basic invocation/audit wrappers are complete. Remediation and approval database operations are not implemented in T05. | MCP contract, transport, schema, read-only, and negative tests | BLOCKED | Test report and MCP contract evidence |
| T06 | P0 | Implement supervisor/workflow plus the provider abstraction and mandatory deterministic fallback | 2h | T01, T04, T05 | app/, agents/ | Real provider interface exists; deterministic fallback is complete, labeled, and never silently selects a hosted provider | Workflow and fallback tests | BLOCKED | Captured incident JSON |
| T07 | P0 | Implement MCP-owned approval lifecycle, atomic consumption, and restricted approved remediation | 1.5h | T02, T05, T06 | app/, agents/, mcp_servers/ | MCP owns a private approval SQLite database with no shared application/MCP database file; application-only registration stores the operator identity and creates an opaque approval reference; MCP atomically consumes that approval and binds incident, action, parameters, and operation ID; restricted remediation execution has no duplicate application-side approval implementation. | Approval lifecycle, authorization, replay, expiry, binding, consumption, and remediation negative tests | BLOCKED | Approval database and audit events |
| T08 | P0 | Implement verification and incident report | 1h | T06, T07 | app/, agents/ | Report includes timeline, evidence, decision, and result | Report schema/E2E test | BLOCKED | Report artifact |
| T09 | P0 | Integrate the three-service Docker Compose stack | 1.5h | T02, T04, T05, T06, T07, T08 | compose, scripts/ | App, demo, and MCP start and pass smoke call over internal Streamable HTTP; no public MCP endpoint or Docker socket | `docker compose config`; smoke script | BLOCKED | Compose logs |
| T10 | P0 | Implement reusable grouped P0 test suites and run mandatory E2E/security validation | 1.5h | T02, T03, T04, T05, T06, T07, T08, T09 | tests/ | Every P0 behavior in `docs/TESTING.md` is covered by grouped reusable suites; separate test functions are not required for every acceptance-test row. Suites cover approval lifecycle, authorization, audit ordering, idempotency/reconciliation, remediation uncertainty, real/fallback LLM behavior, and the mandatory E2E workflow. P1 hardening cases may be grouped or deferred, but P0 safety requirements are complete. | `pytest -q`; lint/type checks; grouped P0 suite and smoke script | BLOCKED | Test and coverage summary |
| T11 | P0 | Rehearse the demo and capture evidence | 1h | T09, T10 | scripts/, docs/ | Repeatable 10-minute demo has real-LLM evidence and a clearly labeled fallback rehearsal | Demo smoke script | BLOCKED | Rehearsal notes |

## Optional Extensions

| ID | Priority | Task | Effort |
|---|---|---|---|
| X01 | P2 | Persistent incident database/UI | 3h |
| X02 | P2 | Additional hosted LLM provider integration beyond the approved initial hosted-provider capability | 2h |
| X03 | P2 | Expanded Terraform AWS sandbox | 2h |
| X04 | P2 | Security agent and vulnerability enrichment | 2h |
