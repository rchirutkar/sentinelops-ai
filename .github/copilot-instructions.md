# SentinelOps AI Copilot Instructions

## Mandatory Workflow

- Work only on an explicitly approved feature branch.
- Stop at documentation/planning until implementation is approved.
- Never commit, push, merge, create pull requests, or change GitHub settings without explicit permission.
- Never provision AWS resources or initialize Terraform until explicitly approved.
- Never connect to production systems or use real credentials.
- Never install dependencies or system packages unless the implementation task is approved and the dependency is declared.

## Architecture Rules

- Prefer the smallest implementation that demonstrates the mandatory workflow.
- LLM output is advisory, not executable policy.
- MCP tools require typed inputs, allow-lists, validation, audit events, and bounded operation.
- Consequential remediation requires an authenticated human decision and a non-expired, single-use approval bound to the exact incident ID, action, and normalized parameters. MCP owns the authoritative approval state. The LLM must never approve, register, consume, or execute an approval.
- Never provide unrestricted shell execution or arbitrary process/network access.
- Synthetic data only.
- Use the explicitly configured LLM provider only. Never silently switch between local and hosted providers. If inference is unavailable, use the clearly labelled DETERMINISTIC_FALLBACK; never represent fallback output as successful LLM inference.
- The only MVP remediation is reset_demo_fault against sentinelops-demo with scope all_demo_faults, through its bounded internal endpoint. Do not add arbitrary shell commands, Docker control, or additional remediation actions without an approved design change.
- Use a stable operation ID and request fingerprint. Never blindly retry an uncertain remediation. Reconcile persisted operation state before reporting success; verify that the persisted operation matches the approved incident, action, and parameters.

## Documentation and Code

- Preserve existing README and `.gitignore` content unless a clear reason requires modification.
- Keep root and docs decisions consistent.
- Document unresolved compatibility decisions instead of claiming unverified support.
- Add tests for every approval bypass and MCP negative case.
- Record assumptions and risks.
