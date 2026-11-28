# Milestones

| Milestone | Scope | Exit Evidence |
|---|---|---|
| M1 Documentation Baseline | Architecture, requirements, plans, and safety rules | This baseline approved for implementation |
| M2 Demo Service | Health/readiness/business endpoints and bounded faults | Unit/E2E tests and Docker startup |
| M3 RAG and MCP | Runbook retrieval, Streamable HTTP MCP, and typed tool contracts | Retrieval evaluation meets defined thresholds; Streamable HTTP transport tests, tool-schema validation, and unauthorized-tool negative tests pass |
| M4 Agent Workflow | Classification, investigation, evidence, and report | Reproducible incident scenario |
| M5 Approval and Remediation | Human decision, exact binding, bounded `reset_demo_fault`, and verification | Approved/rejected, replay, expiry, wrong-action, and wrong-incident evidence |
| M6 Demo-ready Release | Compose stack, tests, guide, and fallback | Clean setup, repeatable demo with successful real-LLM inference, separately labelled deterministic-fallback evidence, and passing mandatory P0 tests.|
