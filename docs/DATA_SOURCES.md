# Data Sources

All sources are synthetic or locally generated.

| Source | Example | Storage | Sensitivity |
|---|---|---|---|
| Incident fixtures | HTTP 500, high latency, configuration drift | JSON fixtures | None/synthetic |
| Demo logs | Timestamped synthetic exceptions and latency | Local JSONL | None |
| Runbooks | 500 troubleshooting, latency, configuration checks | Markdown | None |
| Service status | Health/readiness response snapshots | Runtime memory/SQLite | None |
| Audit events | Decision, actor, tool, result, timestamp | Service-owned append-style JSONL or dedicated audit storage | Potential operator IDs |

Operator identifiers are synthetic or local demo identities only. Do not store passwords, access tokens, approval references, API keys, or other authentication secrets in fixtures, logs, reports, or audit events. Audit records must identify the relevant service and correlation/incident IDs without exposing opaque approval references.

No production logs, credentials, customer records, or infrastructure inventories are allowed.
