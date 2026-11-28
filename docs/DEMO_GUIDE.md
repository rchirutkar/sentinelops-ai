# Demo Guide

## Prerequisites

- WSL Ubuntu.
- Docker with Compose.
- A validated Python runtime/container image.
- A validated local Ollama runtime only for the real-LLM demonstration; neither inference nor the selected model is assumed sufficient.
- Local model runtime and model only if the chosen local option is available.
- Optional fallback: deterministic demo mode with no model download.

## Hardware and External Requirements

Hardware, memory, model licensing, downloads, and API quotas must be documented after compatibility/model selection. No paid API is mandatory.

## Planned Start

```bash
docker compose up --build
python scripts/smoke_demo.py
```

The exact commands are provisional until implementation.

## 10-Minute Demo

1. Trigger a synthetic HTTP 500 fault.
2. Submit a demo incident.
3. Show logs/status evidence and the cited runbook.
4. Show the explicitly configured provider mode and a successful real-LLM incident-analysis response. Separately demonstrate deterministic fallback, clearly labeled `DETERMINISTIC_FALLBACK`.
5. Show proposed remediation and approval prompt.
6. Reject once, showing no state change.
7. Approve and show bounded `reset_demo_fault` execution.
8. Show that the approval is single-use and bound to the exact incident, action, parameters, and operation ID. Demonstrate that a replay or parameter mismatch is rejected.
9. Show health/readiness recovery.
10. Open the incident report and audit timeline.


## Fallback

- Run a separate deterministic fallback rehearsal using prebuilt synthetic incidents.
- Display `DETERMINISTIC_FALLBACK` clearly in the result and report.
- Do not describe fallback output as a successful LLM response.
- If real-LLM inference is unavailable during the rehearsal, record the blocker and arrange a successful real-LLM demonstration before declaring the capstone complete.
- Fallback must not bypass human approval, MCP authorization, or remediation verification.
