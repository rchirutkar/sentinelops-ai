# Project Memory

## Baseline Decisions

- Development: VS Code connected to WSL Ubuntu.
- Testing: local-first.
- Demo application: a dedicated Python FastAPI service named SentinelOps Demo Service.
- Infrastructure: Terraform files may describe a future AWS sandbox, but no AWS resources will be provisioned in this phase.
- Containers: Docker and Docker Compose.
- Source control: GitHub with `feature/* -> uat -> prod`.
- Documentation: planning and review precede implementation.
- Python: Python 3.12 remains the candidate runtime until actual pinned dependencies pass in a disposable container; 3.13 is the alternative, while 3.14 is unvalidated.
- AI: local/open-source components are preferred. A hosted LLM is an optional alternative only when explicitly configured; provider switching must never happen silently.
- RAG: SQLite FTS5/BM25 is the selected low-complexity MVP; local embeddings and vector search are optional.
- Deployment: three containers at MVP: orchestrator/app, demo service, and MCP server.
- MCP: Streamable HTTP on the internal Compose network; no public endpoint or Docker socket.
- Remediation: only `reset_demo_fault` through a bounded demo-service endpoint.
- LLM: real local inference is mandatory for the full AI-assisted demo; Ollama and Qwen2.5 0.5B are initial candidates, with 1.5B as a secondary candidate subject to compatibility and performance testing. Deterministic fallback must be labelled DETERMINISTIC_FALLBACK and must never be represented as successful LLM inference.
- Audit: MVP JSONL/SQLite append-style events record required fields but do not provide cryptographic tamper evidence.
- Safety: synthetic data only, no unrestricted shell, and explicit human approval for consequential actions. 
- Approval: single-use, expiring approval is bound to the exact incident, action, and normalized parameters. MCP owns the authoritative approval state; only an authenticated human decision can authorize execution. Approval and remediation execution are separate from model-visible tools.

## Repository State

- Initial worktree contained README.md and the planning prompt.
- `.gitignore` contains an existing `Prompts/` entry that is preserved.
- Current branch: `feature/docs-foundation`.
- Application code, agents, MCP servers, RAG implementation, and Terraform deployment are not started.
