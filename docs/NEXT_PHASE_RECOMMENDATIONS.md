# SentinelOps AI — Next Phase Recommendations

## 1. Objective

The current SentinelOps AI implementation has completed its planned T02–T11 milestones, with 91 automated tests passing and a successful deterministic-fallback demonstration.

The next phase should focus on making the platform easier to demonstrate, integrating it with real DevOps systems, and preparing it for a secure deployment environment.

This document defines recommendations for future development. These are proposals, not completed features.

## 2. Recommended Priorities

| Priority | Recommendation | Purpose |
|---|---|---|
| P0 | Finalize documentation and demo evidence | Make the capstone reproducible |
| P1 | Production-grade authentication | Replace MVP header-based identity |
| P1 | Jenkins read-only integration | Investigate CI/CD failures |
| P1 | GitHub Actions read-only integration | Investigate workflow failures |
| P1 | Monitoring integration | Receive and investigate alerts |
| P2 | AWS CloudWatch integration | Investigate infrastructure incidents |
| P2 | Kubernetes integration | Investigate cluster incidents |
| P2 | Controlled remediation connectors | Execute explicitly approved actions |
| P2 | UAT deployment | Validate remote deployment |
| P3 | Real LLM inference | Evaluate an actual local or hosted model |
| P3 | RAG improvements | Improve retrieval relevance and evaluation |

## 3. Phase 1 — Capstone Demonstration Readiness

Before adding new functionality:

- Keep a repeatable local Docker Compose setup.
- Maintain a clear start, test, demo and cleanup procedure.
- Capture screenshots or terminal evidence of the successful workflow.
- Include automated test results.
- Demonstrate both approval and rejection.
- Demonstrate persisted operation status.
- Clearly disclose deterministic fallback rather than claiming LLM inference.
- Keep known limitations in the README and demonstration materials.

**Completion criteria:** A reviewer can reproduce the demonstration using the execution guide without requiring undocumented manual steps.

## 4. Phase 2 — Authentication and Security Hardening

The existing header-based identity mechanism is suitable only for the current MVP.

Recommended changes:

1. Introduce a verified identity provider or authentication gateway.
2. Validate authenticated user identity server-side.
3. Implement role-based authorization.
4. Separate investigation permissions from remediation permissions.
5. Restrict remediation to allow-listed actions.
6. Use dedicated service identities for external integrations.
7. Store credentials in a secrets manager.
8. Add audit retention and access controls.
9. Add negative security tests for unauthorized requests.

**Completion criteria:** No remediation can execute without an authenticated, authorized operator and a valid approval bound to the requested operation.

## 5. Phase 3 — Jenkins Integration

Jenkins should be the first CI/CD integration candidate.

Initial read-only capabilities:

- Retrieve job information.
- Retrieve build status.
- Retrieve failed build logs.
- Identify repeated build failures.
- Correlate failures with runbook information.
- Generate an incident assessment.

Proposed workflow:

```text
Jenkins Build Failure
        |
        v
SentinelOps Integration
        |
        v
Incident Investigation
        |
        v
MCP + RAG + Agent
        |
        v
Assessment and Recommendation
        |
        v
Human Review
```

Future approved capabilities could include rerunning a failed job or initiating a controlled rollback.

Do not provide unrestricted Jenkins credentials or arbitrary pipeline execution.

## 6. Phase 4 — GitHub Actions Integration

Use a dedicated GitHub App or narrowly scoped token.

Initial capabilities:

- Receive workflow failure notifications.
- Retrieve workflow run metadata.
- Retrieve job and step results.
- Summarize test failures.
- Retrieve relevant troubleshooting guidance.
- Generate incident reports.

Future approved actions:

- Rerun a failed workflow.
- Request a controlled deployment rollback.
- Trigger an explicitly approved workflow.

Start with read-only integration and synthetic test events.

## 7. Phase 5 — Monitoring Integration

Recommended initial monitoring integrations:

### Prometheus and Alertmanager

- Receive alert notifications.
- Investigate high CPU and memory usage.
- Analyze latency alerts.
- Correlate metrics with logs.
- Retrieve relevant runbooks.

### Grafana

- Link incident reports to relevant dashboards.
- Include relevant metric observations.
- Provide operators with investigation context.

### AWS CloudWatch

Future capabilities:

- Investigate EC2 health alarms.
- Analyze application errors.
- Investigate RDS connectivity and resource alarms.
- Retrieve relevant operational runbooks.

Use read-only permissions initially.

## 8. Phase 6 — Kubernetes Integration

Introduce Kubernetes integration after the monitoring and authentication layers are established.

Initial read-only capabilities:

- List relevant pods.
- Inspect pod status.
- Retrieve events.
- Review deployment status.
- Investigate CrashLoopBackOff.
- Retrieve relevant Kubernetes runbooks.

Future controlled actions:

- Restart an approved workload.
- Roll back an approved deployment.
- Scale a workload within explicitly defined limits.

Use a dedicated Kubernetes service account with narrowly scoped RBAC.

Never expose unrestricted cluster-admin permissions to the agent.

## 9. Phase 7 — Real LLM and RAG Improvements

The current implementation uses `DETERMINISTIC_FALLBACK`.

Future work should evaluate:

- A compatible local Ollama model.
- Bounded inference latency.
- Memory consumption.
- Structured assessment output.
- Failure handling and timeouts.
- Prompt-injection resistance.
- Reproducible model configuration.

RAG improvements:

- Improve the existing top-1 retrieval result.
- Expand the synthetic evaluation corpus.
- Compare keyword and semantic retrieval.
- Measure Precision@K, Recall@K and MRR.
- Keep evaluation queries unchanged when comparing experiments.

Do not claim real model inference until a genuine inference request and response have been validated.

## 10. Phase 8 — UAT Deployment

A remote deployment should follow security and cost review.

Suggested AWS components:

| Component | Possible AWS service |
|---|---|
| Container registry | ECR |
| Application runtime | ECS |
| Database | RDS |
| Secrets | Secrets Manager |
| Monitoring | CloudWatch |
| Identity | IAM |
| Network isolation | VPC and security groups |

Before deployment:

- Replace MVP authentication.
- Establish TLS.
- Review network exposure.
- Configure persistent storage.
- Configure backups and recovery.
- Establish resource limits.
- Add health checks.
- Define deployment rollback.
- Review IAM permissions.
- Estimate ongoing costs.

No AWS resources should be provisioned without explicit approval.

## 11. Integration Architecture

The recommended long-term architecture is:

```text
Jenkins / GitHub Actions
Prometheus / Grafana
AWS CloudWatch
Kubernetes
        |
        v
Integration Layer
        |
        v
SentinelOps API
        |
        v
Agent Orchestrator
        |
        +------ MCP Tools
        |
        +------ RAG Pipeline
        |
        v
Incident Assessment
        |
        v
Human Approval
        |
        v
Allow-listed Remediation
        |
        v
Verification and Audit
        |
        v
Incident Report
```

Keep the integration layer separate from the agent's reasoning logic. Each external system should have its own authenticated, narrowly scoped connector.

## 12. Recommended Implementation Order

| Order | Milestone | Expected result |
|---|---|---|
| 1 | Documentation and demo evidence | Reproducible capstone |
| 2 | Authentication hardening | Secure operator identity |
| 3 | Jenkins read-only | First CI/CD integration |
| 4 | GitHub Actions read-only | Second CI/CD integration |
| 5 | Prometheus integration | Monitoring-driven investigation |
| 6 | AWS CloudWatch integration | Infrastructure investigation |
| 7 | Kubernetes read-only | Cluster investigation |
| 8 | Controlled remediation | Explicitly approved actions |
| 9 | Real LLM evaluation | Verified inference |
| 10 | UAT deployment | Remote environment validation |

## 13. Non-negotiable Security Principles

- No arbitrary shell execution.
- No unrestricted Docker or host access.
- No unrestricted AWS credentials.
- No unrestricted Kubernetes permissions.
- No autonomous approval.
- No remediation without explicit authorization.
- No blind retries after uncertain execution.
- All remediation actions must be allow-listed.
- All actions must be auditable.
- External integrations must fail closed.

## 14. Final Recommendation

Treat the current SentinelOps AI implementation as a successful local-first capstone foundation.

The next major milestone should be a read-only Jenkins integration, followed by authentication hardening and monitoring integration.

Do not prioritize autonomous remediation or production deployment before these foundations are complete.

**The long-term objective is a secure, auditable DevOps incident investigation and controlled remediation platform, not an unrestricted autonomous operations agent.**