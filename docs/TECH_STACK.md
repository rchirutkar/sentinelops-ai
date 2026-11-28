# Technology Stack

## Final Baseline

| Area | Choice | Rationale | Verification |
|---|---|---|---|
| API | Python FastAPI | Lightweight and suitable for local demo services | Pin versions after compatibility smoke test |
| Runtime | Python 3.12 candidate | Current environment lacks 3.12/3.13 and 3.14 is unvalidated | Container build and package imports |
| Containers | Docker Compose | Repeatable local stack | `docker compose config` and startup |
| Agent framework | Start with an explicit workflow plus framework-agnostic agents | Lowest complexity and time risk | Replace only if framework proves necessary |
| RAG | SQLite FTS5/BM25 as MVP; embedded local vectors are optional | Low operational complexity and no paid service | Retrieval fixture test |
| MCP | Model Context Protocol SDK where compatible | Standardizes typed tools | Schema and negative tests |
| LLM | Ollama preferred local runtime; Qwen 2.5 0.5B initial candidate, 1.5B secondary; provider abstraction; deterministic fallback | Real local inference in the mandatory workflow, CPU-compatible, no paid dependency | Measured memory, latency, and quality in WSL |
| Storage | Separate SQLite databases for MCP approvals and demo operations; JSON/JSONL for reports and audit exports | Simple local persistence with clear service ownership | Integrity, atomicity, reconciliation, and export tests |
| IaC | Terraform for future AWS boundary | Planning without provisioning | Format/validate only; init/plan not in planning phase |

## Python Compatibility

Python 3.14.4 is present but is not currently validated. **Python 3.12 remains the candidate runtime.** Python 3.13 is the alternative if pinned dependency compatibility requires it. Before implementation, compatibility must be verified using the actual pinned dependency set in a disposable container. Package imports and a minimal smoke test must pass before a runtime is selected. No version is considered passed by this planning document.

Verify that the selected Python runtime's SQLite build supports FTS5 by executing a small virtual-table creation and search test.

## LLM Runtime

The development environment has an Intel Core i5-8250U, 8 logical CPUs, approximately 7.7 GiB WSL memory, approximately 3.2 GiB currently available, and no NVIDIA GPU. The design therefore prefers small quantized CPU-compatible models.

- Preferred runtime: Ollama.
- Initial model candidate: Qwen 2.5 0.5B.
- Secondary candidate: Qwen 2.5 1.5B.
- Select a model only after measuring memory usage, inference latency, and incident-analysis quality.
- Neither model size nor the Ollama runtime is assumed sufficient before testing.

### Model Selection by Environment

- Development and capstone testing prioritize fast iteration using Qwen 2.5 0.5B.
- Qwen 2.5 1.5B is an optional local comparison to evaluate whether additional model capacity improves incident-analysis quality enough to justify its resource and latency cost.
- The selected development model must pass the structured-output and synthetic incident evaluation criteria in `docs/TESTING.md`.
- Future production deployments may use a larger model if the target infrastructure supports its memory, inference throughput, latency, and operational cost requirements.
- Model selection must remain configurable through the provider/model configuration. Application workflows, MCP contracts, approval controls, and security policies must not depend on a particular model size or vendor.
- Changing the model must not weaken deterministic validation, human approval, or MCP authorization.

Provider responsibilities are separated behind a common interface: local Ollama, explicitly configured hosted free-tier, and deterministic fallback. A hosted provider is optional, must require explicit configuration, and must document quota and data handling. It must never be selected automatically as fallback.

```text
Recommended validation candidate: python:3.12-slim
Fallbacks: python:3.13-slim, then reconsider 3.14 only after package evidence
```

## Dependencies

- Mandatory runtime: FastAPI, Uvicorn (ASGI server), Pydantic, HTTP client, official MCP Python SDK (subject to compatibility validation).
- Mandatory development/test: pytest, pytest-asyncio, HTTPX, Ruff.
- Optional: Ollama runtime, vector library, observability library.
- Paid: none mandatory.

Exact package versions will be pinned after T01 compatibility validation. Avoid adding an agent framework unless the implementation demonstrates a concrete need.
