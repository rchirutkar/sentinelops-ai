# Agents Documentation

# Agents

T06 provides a single incident investigation orchestrator in
`agents/orchestrator.py`. It accepts a known synthetic incident ID and:

1. Calls only the five approved Reader MCP tools.
2. Retrieves cited runbook evidence through the existing local RAG pipeline.
3. Treats logs, incident descriptions, and runbooks as untrusted evidence.
4. Sends bounded, redacted evidence to an explicitly configured provider.
5. Validates the provider result against `IncidentAssessment`.

The provider abstraction is in `app/providers.py`. Ollama is supported only
when explicitly configured through `SENTINELOPS_LLM_PROVIDER=ollama`;
deterministic fallback requires either explicit deterministic selection or
`SENTINELOPS_ALLOW_DETERMINISTIC_FALLBACK=true`. Fallback assessments are
labelled exactly `DETERMINISTIC_FALLBACK` and never claimed as real LLM output.

The orchestrator never registers, approves, consumes, or executes remediation.
Application-only MCP names are rejected outside the approved Reader allow-list.
