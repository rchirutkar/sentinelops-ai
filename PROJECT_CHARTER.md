# Project Charter

## Purpose

SentinelOps AI is a two-day capstone demonstrating agentic DevSecOps incident investigation and controlled remediation on local infrastructure.

## Success Criteria

- A user can submit a synthetic incident and see a classified, explainable investigation.
- The system retrieves relevant local runbooks using RAG.
- MCP tools expose a fixed set of read and approved remediation operations.
- Consequential remediation requires explicit approval.
- A report and append-style MVP audit event sequence are produced, with persistence and ordering checks. The implementation must not claim tamper-proof or tamper-evident auditing.
- A real LLM inference run is demonstrated, with deterministic fallback clearly labeled when unavailable.
- The complete demo runs locally with Docker Compose.

## Scope

In scope: synthetic incident intake, logs, health checks, bounded fault injection, RAG, a supervisor plus focused agents, MCP diagnostics, approval, one fixed, bounded synthetic fault-reset remediation (reset_demo_fault) requiring explicit human approval, with operation tracking and post-remediation verification, verification, reporting, and audit history.

Out of scope: production connectivity, unrestricted shell access, real cloud automation, autonomous consequential actions, SLA/SOC automation, paid mandatory services, SOC 2 certification, and disaster recovery infrastructure.

## Constraints

- 16 hours of implementation time across two days.
- No AWS provisioning or paid mandatory APIs.
- Synthetic data and bounded demo faults only.
- Human approval is required for remediations that change runtime or configuration state.
- Documentation precedes implementation.

## Roles

- Product/owner: approves scope and remediation actions.
- Architect/engineer: implements bounded components.
- Reviewer: checks safety, tests, and documentation.
