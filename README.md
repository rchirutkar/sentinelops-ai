# SentinelOps AI

Agentic AI DevSecOps Automation Platform for local-first incident investigation and controlled remediation.

## Project Status

T02-T09 implementation milestones are pushed. T10 final P0 validation and T11
repeatable demo preparation are complete. T01 Ollama inference remains blocked;
real-LLM success is not claimed.

## Capstone Goal

Demonstrate a bounded end-to-end workflow that can:

1. Accept and classify a synthetic incident.
2. Inspect synthetic logs and service status.
3. Retrieve relevant runbooks with RAG.
4. Coordinate focused monitoring, troubleshooting, and reporting agents.
5. Invoke permission-checked MCP diagnostic tools.
6. Require an authenticated human decision and a single-use, expiring approval bound to the exact incident, action, and normalized parameters.
7. Execute one fixed, bounded reset_demo_fault remediation in the synthetic demo environment, only after explicit human approval, with operation tracking and post-remediation verification. Execute only the approved, allow-listed remediation through MCP; never allow the LLM to authorize or directly execute it.
8. Verify the persisted operation result and service health, then generate an incident report and append-style audit events without exposing secrets or opaque approval references.

## Documentation Baseline

- [Memory](MEMORY.md)
- [Project Charter](PROJECT_CHARTER.md)
- [Requirements](REQUIREMENTS.md)
- [Roadmap](ROADMAP.md)
- [Milestones](MILESTONES.md)
- [Task Planner](TASK_PLANNER.md)
- [Changelog](CHANGELOG.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Technology Stack](docs/TECH_STACK.md)
- [Cost Estimation](docs/COST_ESTIMATION.md)
- [Data Sources](docs/DATA_SOURCES.md)
- [RAG Pipeline](docs/RAG_PIPELINE.md)
- [Agent Design](docs/AGENT_DESIGN.md)
- [MCP Design](docs/MCP_DESIGN.md)
- [Workflows](docs/WORKFLOWS.md)
- [Security](docs/SECURITY.md)
- [Testing](docs/TESTING.md)
- [Demo Guide](docs/DEMO_GUIDE.md)
- [Execution, Testing, Debugging & Integration Guide](docs/EXECUTION_AND_INTEGRATION_GUIDE.md)
- [Next Phase Recommendations](docs/NEXT_PHASE_RECOMMENDATIONS.md)
- [Terraform Scope](docs/TERRAFORM_SCOPE.md)

## Confirmed Development Strategy

- Local-first testing environment.
- Dedicated FastAPI demonstration application.
- Terraform scope and design are documented for a future AWS sandbox; no Terraform configuration or AWS resources are included in this phase.
- No AWS provisioning during the initial capstone.
- Python 3.12 is the candidate runtime and 3.13 the alternative. The selected version must pass pinned-dependency imports, disposable-container smoke tests, MCP SDK/Streamable HTTP compatibility, and Ollama model loading and inference checks. Python 3.14 remains unvalidated.
- RAG, agent orchestration, MCP tools, controlled automation, and human approval.
- Docker and Docker Compose for repeatable local execution.
- Real LLM inference is mandatory; Ollama with a small Qwen 2.5 model is preferred, hosted inference is explicit opt-in, and fallback runs are labeled.
- MCP uses Streamable HTTP internally; it has no public endpoint or Docker socket.

## Development Workflow

Feature branches -> UAT -> Prod.

All changes must be reviewed and tested before merging.

This repository is currently on `feature/docs-foundation`. T02-T11 implementation
and validation milestones are tracked in `TASK_PLANNER.md`; T01 Ollama inference
remains blocked and no AWS resources are provisioned.

## Authoritative Repository Structure

| Path | Responsibility | Status |
|---|---|---|
| `app/` | FastAPI orchestrator/API, workflow, reporting, and RAG library integration | T06-T09 implemented |
| `demo_service/` | Separate FastAPI service with synthetic faults | T02 implemented |
| `agents/` | Workflow roles and optional future specialist modules | T06 implemented |
| `mcp_servers/` | One MCP server and allow-listed tools | T05/T07 implemented |
| `rag/` | Runbooks, ingestion, SQLite retrieval, and evaluation fixtures | T04 implemented |
| `skills/` | Optional reusable bounded agent capabilities | Deferred |
| `scripts/` | Setup and demo smoke helpers | T09/T11 implemented |
| `tests/` | Unit, integration, E2E, and negative tests | T02-T10 implemented |
| `infrastructure/terraform/` | Future AWS sandbox documentation/configuration | Documentation only; configuration not implemented |
| `docs/` | Architecture and implementation planning | Implemented documentation |

Use `python scripts/smoke_demo.py` for the local deterministic fallback demo.
The script requires Docker Compose. No model download or hosted provider is used.
