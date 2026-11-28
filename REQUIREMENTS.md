# Requirements

## Functional Requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Accept incident details, including type, affected demo service, symptoms, and optional synthetic log references. | Mandatory |
| FR-02 | Classify incidents and retain a rationale, evidence references, and an optional model-reported confidence indicator that is not treated as a security authorization decision. | Mandatory |
| FR-03 | Read synthetic application logs and service status through MCP tools. | Mandatory |
| FR-04 | Retrieve relevant runbooks using RAG. | Mandatory |
| FR-05 | Coordinate supervisor, troubleshooting, and reporting responsibilities. | Mandatory |
| FR-06 | Present remediation proposals and require explicit approval. | Mandatory |
| FR-07 | Execute only allow-listed, bounded remediation operations. | Mandatory |
| FR-08 | Verify service health after remediation. | Mandatory |
| FR-09 | Generate a Markdown/JSON incident report and append-style audit events without exposing credentials, opaque approval references, or sensitive authentication material. | Mandatory |
| FR-10 | Support security specialist classification as a lightweight review capability rather than a separate agent where practical. | Optional |
| FR-11 | Persist incident history in a local database. | Optional extension |
| FR-12 | Record incident, correlation, tool/action, actor, approval decision, timestamp, and outcome for each audit event. | Mandatory |
| FR-13 | Demonstrate real LLM inference through a provider abstraction in the mandatory end-to-end workflow. | Mandatory |
| FR-14 | Provide deterministic fallback with explicit fallback-mode labeling when inference is unavailable. | Mandatory |
| FR-15 | Execute only `reset_demo_fault` with exact bounded parameters through the demo service remediation endpoint. | Mandatory |
| FR-16 | Enforce approval binding, expiry, single-use atomic consumption, and human-only issuance. | Mandatory |
| FR-17 | Strictly validate every MCP tool schema and reject unknown or prohibited values. | Mandatory |
| FR-18 | Prevent concurrent remediation and automatically retrying uncertain outcomes. | Mandatory |
| FR-19 | Verify demo health after remediation and record execution/verification results. | Mandatory |

## Non-Functional Requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-01 | Demo setup | One documented Docker Compose start command |
| NFR-02 | Investigation completion | 30 seconds nominal target with local model, excluding model download |
| NFR-03 | Security | No direct shell input and no remediation without approval |
| NFR-04 | Reproducibility | Pin major/runtime dependencies and container versions |
| NFR-05 | Observability | Correlation ID on incident workflow and audit events |
| NFR-06 | Testability | Unit and end-to-end tests cover mandatory happy/negative paths |
| NFR-07 | Data | No real credentials or production data |
| NFR-08 | Availability | Local service restart does not delete source/runbook files |
| NFR-09 | Audit integrity | MVP uses append-style JSONL or SQLite events; no tamper-evidence claim unless a tested mechanism is added |
| NFR-10 | MCP transport | Streamable HTTP on the internal Compose network; no public endpoint or Docker socket |
| NFR-11 | LLM privacy | Hosted inference is opt-in; local synthetic data is never silently sent externally |

NFR-02 is a measured nominal performance objective, not a hard timeout or a guarantee. Record model, hardware, prompt size, inference latency, and total workflow duration. A performance miss must not weaken validation, approval, or verification controls.

## Acceptance Criteria

- AC-01: The demo can trigger HTTP 500, high-latency, and configuration-drift scenarios within configured bounds.
- AC-02: An incident can be investigated and receives at least one retrieved runbook reference.
- AC-03: A remediation proposal cannot execute before approval.
- AC-04: Approved remediation is allow-listed and produces a verification result.
- AC-05: Audit output includes incident ID, tool, actor, decision, timestamp, and outcome.
- AC-06: Documentation setup can be followed on a fresh local environment after dependencies are validated.
