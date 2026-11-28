# Changelog

## Unreleased

- Added documentation and planning baseline.
- Recorded the feature branch and local-only implementation strategy.
- Added architecture, requirements, testing, security, RAG, agent, MCP, cost, data, Terraform, and demo planning documents.
- Preserved existing README content and `.gitignore` changes.
- Reconciled the mandatory roadmap to exactly 16 hours.
- Finalized the three-container deployment concept and local-first RAG recommendation.
- Clarified Python runtime candidates, Terraform status, and MVP audit guarantees.
- Removed container restart from mandatory remediation and defined bounded `reset_demo_fault` parameters.
- Added approval binding, expiry, replay, and atomic-consumption requirements.
- Added Streamable HTTP MCP transport and internal-network boundaries.
- Added mandatory real-LLM workflow with Ollama/Qwen candidates and explicit deterministic fallback labeling.
- Changed T10 to P0 and reconciled all mandatory task estimates to exactly 16 hours.
- Strengthened approval, strict MCP validation, network boundaries, remediation execution controls, audit fields, and fail-safe testing.
- Added MCP-authoritative approval consumption, bounded diagnostic and remediation contracts, MCP output safeguards, and Streamable HTTP hardening.
- Restricted remediation from model-visible tools, added separate app-MCP and MCP-demo networks, and documented stable operation IDs and uncertain-result reconciliation.
- Bound operation IDs to approved executions and added restart-persistent demo idempotency and consumed-approval audit-failure behavior.
- Added MCP-owned approval SQLite ownership and crash-safe named-volume demo idempotency.
- Added cryptographically random, caller-bound approval references and read-only operation reconciliation semantics.
- Added authenticated local human-operator identity propagation and stale `in_progress` recovery rules.
- Updated workflow ordering, failure paths, pre/post-state semantics, and stable operation-ID display.
