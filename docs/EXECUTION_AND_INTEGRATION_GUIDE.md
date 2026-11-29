# SentinelOps AI — Execution, Testing, Debugging & Integration Guide

## 1. Purpose

This guide explains how to:

1. Start and stop SentinelOps AI locally.
2. Execute automated tests and integration validation.
3. Demonstrate the complete incident investigation and remediation workflow.
4. Debug failures in real time.
5. Understand the deployment approach.
6. Integrate SentinelOps AI with other DevOps projects and pipelines.

**Current implementation status**

| Component | Status |
|---|---|
| FastAPI demo service | Implemented |
| RAG retrieval | Implemented |
| MCP server and diagnostic tools | Implemented |
| Agent orchestration | Implemented |
| Deterministic fallback | Implemented |
| Human approval and controlled remediation | Implemented |
| Incident reporting | Implemented |
| Docker Compose isolation | Validated |
| Persistent operation state | Validated |
| Automated tests | 91 passed |
| Real Ollama inference | Not verified |
| AWS deployment | Not performed |

The current application is a local demonstration environment, not a production-ready autonomous remediation platform.

---

## 2. Prerequisites

Run commands from the project root:

```bash
cd ~/Projects/personal/sentinelops-ai
```

Verify the environment:

```bash
docker --version
docker compose version
python3 --version
git --version
```

Check the current branch and working tree:

```bash
git branch --show-current
git status --short
```

Expected branch:

```text
feature/docs-foundation
```

Do not accidentally stage the unrelated `.gitignore` change.

---

## 3. Start the application

### Step 1 — Validate Docker Compose configuration

```bash
docker compose config
```

Expected: valid Compose configuration without errors.

### Step 2 — Build and start services

```bash
docker compose up -d --build
```

Check running containers:

```bash
docker compose ps
```

Check container health:

```bash
docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
```

### Step 3 — Check application health

Use the configured loopback application port from `docker compose config`.
The current Compose configuration publishes the app as `127.0.0.1:8080`.

```bash
curl -i http://127.0.0.1:8080/health
```

The app currently exposes `/health`; `/ready` is not an application endpoint.

### Step 4 — Run the smoke test

```bash
python scripts/smoke_demo.py
```

Expected:

```text
DEMO_PASS=PASS
```

This is the quickest end-to-end demonstration check.

---

## 4. Execute the complete validation

Run these checks before a demonstration or after a code change.

### A. Full automated test suite

```bash
docker build --pull=false \
  --file mcp_servers/Dockerfile \
  --target test \
  --tag sentinelops-mcp-test:local .
```

```bash
docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --user 10001:10001 \
  sentinelops-mcp-test:local \
  python -m pytest -q -p no:cacheprovider /app/tests
```

Expected result:

```text
91 passed
```

The exact test count may change as the project evolves.

### B. Compose configuration

```bash
docker compose config
```

### C. T08 and T09 integration validation

```bash
python scripts/validate_t08_t09.py
```

Expected:

```text
T09_COMPOSE_VALIDATION=PASS
```

### D. Demo smoke test

```bash
python scripts/smoke_demo.py
```

Expected:

```text
DEMO_PASS=PASS
```

### E. Git whitespace validation

```bash
git diff --check
```

---

## 5. Run the live demonstration

The demonstration should follow this sequence.

| Step | Activity | Expected behaviour |
|---|---|---|
| 1 | Start Compose services | Containers start |
| 2 | Check service health | Health checks pass |
| 3 | Select a synthetic incident | Incident details are available |
| 4 | Investigate incident | Agent gathers evidence through MCP |
| 5 | Retrieve runbook information | RAG returns relevant evidence |
| 6 | Generate assessment | Structured assessment is produced |
| 7 | Inspect inference mode | `DETERMINISTIC_FALLBACK` is visible |
| 8 | Reject remediation | No state change occurs |
| 9 | Request explicit approval | Human approval is recorded |
| 10 | Execute approved action | Only the allowed remediation executes |
| 11 | Verify operation | Persisted operation status is checked |
| 12 | Generate report | Incident report includes investigation and execution evidence |

### Suggested demo narration

**Part 1 — Incident detection**

Introduce a synthetic incident such as HTTP 500 or high latency.

Explain that the system uses synthetic incident data rather than a real production environment.

**Part 2 — Agent investigation**

Show how the agent retrieves incident details, application logs, and relevant runbook information through MCP and RAG.

**Part 3 — Assessment**

Show the structured incident assessment and explain that the current implementation uses:

```text
DETERMINISTIC_FALLBACK
```

Do not describe this as a successful live LLM inference.

**Part 4 — Human approval**

Demonstrate rejection first. Explain that rejection must not change the simulated fault state.

Then demonstrate a separate explicit approval and controlled remediation.

**Part 5 — Verification and reporting**

Show the persisted operation status and generated incident report.

Explain that approval is single-use and that uncertain execution outcomes must not trigger blind retries.

Use the existing demo script and documented workflow rather than inventing API endpoints or manually bypassing approval checks.

---

## 6. Real-time debugging

Keep separate terminal windows open during the demonstration.

### Terminal 1 — Container status

```bash
watch -n 2 'docker compose ps'
```

### Terminal 2 — Follow application logs

```bash
docker compose logs -f --tail=100
```

To inspect a particular service:

```bash
docker compose logs -f --tail=100 <service-name>
```

Use the actual service names from:

```bash
docker compose config --services
```

### Terminal 3 — Resource consumption

```bash
docker stats
```

### Terminal 4 — Execute tests or API checks

```bash
python scripts/smoke_demo.py
```

For application health:

```bash
curl -v http://localhost:<configured-port>/health
```

### Debugging reference

| Symptom | Investigation |
|---|---|
| Container exits | `docker compose ps -a` |
| Service keeps restarting | `docker compose logs --tail=200 <service-name>` |
| Health check fails | Inspect `/health`, `/ready`, and container logs |
| MCP initialization fails | Inspect MCP server logs and internal network configuration |
| MCP tool not discovered | Check MCP initialization and tool discovery tests |
| RAG returns unexpected results | Review runbook fixtures, retrieval queries and evaluation results |
| Assessment fails schema validation | Inspect orchestrator logs and assessment tests |
| Approval rejected | Check operator identity, incident, action, parameters and expiry |
| Replay rejected | Expected security behaviour for a consumed approval |
| Remediation fails | Check operation status and audit records |
| Operation is uncertain | Reconcile existing operation; do not blindly retry |
| Report generation fails | Inspect reporting logs and T08 report tests |
| State disappears after restart | Check named volumes and Compose volume configuration |

### Inspect container configuration

```bash
docker compose config
docker compose config --services
docker volume ls
docker network ls
```

Inspect a particular container:

```bash
docker inspect <container-name>
```

### Restart a service during debugging

```bash
docker compose restart <service-name>
```

Then inspect:

```bash
docker compose logs --tail=100 <service-name>
docker compose ps
```

Avoid deleting volumes during routine debugging because operation state is persisted there.

---

## 7. Restart and persistence test

The project has validated persistence across an actual demo container restart.

To repeat the test:

1. Execute a demo operation.
2. Record its operation ID and status.
3. Restart the demo service:

```bash
docker compose restart <demo-service-name>
```

4. Check the operation again using the existing operation-status workflow.
5. Verify that its previous status and fingerprint remain unchanged.

Do not use `docker compose down -v` for this test.

---

## 8. Stop the demo and clean up

Stop containers while retaining persistent volumes:

```bash
docker compose down
```

Start again when required:

```bash
docker compose up -d --build
```

Only when intentionally resetting all demo state:

```bash
docker compose down -v
```

**Warning:** The `-v` option deletes Compose-managed named volumes and therefore removes persisted demo operation state.

---

## 9. Deployment roadmap

### Phase 1 — Current: local deployment

```text
Developer workstation / WSL
          |
          v
    Docker Compose
          |
          +---- FastAPI application
          |
          +---- MCP server
          |
          +---- Demo service
          |
          +---- Persistent SQLite volume
```

Status: Implemented and validated.

### Phase 2 — Development or UAT environment

Before deploying remotely:

- Add proper authentication and authorization.
- Replace MVP header-based identity with a verified identity mechanism.
- Define TLS and network boundaries.
- Configure external secrets management.
- Add persistent database backup and recovery.
- Add centralized logging and monitoring.
- Define deployment and rollback procedures.
- Review container resource limits and security policies.
- Verify all service ports and network exposure.
- Add integration and security tests for the target environment.

A small isolated development environment can be used for initial deployment testing. Do not expose the current MVP authentication model to an untrusted network.

### Phase 3 — Production architecture (future)

A possible AWS architecture:

```text
CI/CD Pipeline
      |
      v
Container Image Registry
      |
      v
Deployment Platform
      |
      +---- SentinelOps API
      |
      +---- MCP Service
      |
      +---- Agent Orchestrator
      |
      +---- Persistent Data Store
      |
      +---- Centralized Logging
      |
      v
DevOps Integrations
      |
      +---- Monitoring
      +---- Incident Management
      +---- CI/CD
      +---- Infrastructure Automation
```

Status: Future roadmap only. No AWS resources, Terraform configuration,
hosted inference, external integrations, or production deployment are included
in the current repository milestone.