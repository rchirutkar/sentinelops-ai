# Task Planner

Status values: BLOCKED, READY, IN_PROGRESS, IN_REVIEW, DONE. T02 is DONE after final human acceptance. T03 and T04 are DONE. T05 is DONE after final human acceptance. T01 remains blocked on bounded Ollama inference.

Mandatory implementation and validation tasks total exactly **16 hours**. Optional extensions are excluded.

`M1 approval` means the M1 Documentation Baseline milestone has been reviewed and explicitly approved to begin implementation. It does not authorize Git operations, infrastructure deployment, package installation, or model downloads by itself; those actions begin only within the approved implementation task.

Task sequencing follows M1 -> M2 -> M3 -> M4 -> M5 -> M6: T01 establishes implementation compatibility, T02-T05 build the demo and MCP foundations, T06-T08 implement the workflow and approved execution, T09 integrates the stack, and T10-T11 validate and demonstrate it.

| ID | Priority | Task | Effort | Dependencies | Affected Modules | Acceptance Criteria | Validation | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| T01 | P0 | Validate pinned Python/dependencies, MCP SDK/Streamable HTTP compatibility, and local-LLM viability | 1.5h | M1 approval | app/, Docker, mcp_servers/, docs | Evaluate Python 3.12 as the primary candidate and Python 3.13 as the fallback. Select the version only after pinned dependency imports, container-smoke checks, and MCP SDK/Streamable HTTP compatibility tests pass. Ollama loads one 0.5B or 1.5B candidate and produces a bounded synthetic response without assuming GPU acceleration. Model tuning is out of scope. | `docker build`; package/SDK import and transport smoke tests; Ollama load/inference smoke test | BLOCKED | Python 3.12.16 and 3.13.18 container builds/import checks PASS; MCP 1.30.0 actual Streamable HTTP initialize/discovery/call PASS; bounded 0.5B inference UNVERIFIED because Ollama/model is unavailable and downloads are prohibited. See T01 Validation Evidence below. |
| T02 | P0 | Implement the demo FastAPI service | 2h | T01 | demo_service/, tests/ | Health, readiness, synthetic business API, bounded predefined faults, persistent/idempotent remediation operations, and verified post-state | Pinned-container focused tests; runtime image build; Compose config validation | DONE | Human acceptance recorded. All 10 final review checks passed; 19 focused tests passed. Operation IDs/fingerprints, idempotency, SQLite transaction boundaries, failure versus uncertain outcomes, persisted app recreation, SQLite failures, bounded remediation, and T02 scope were validated. Actual process/container-crash recovery is NOT VERIFIED; container restart/network isolation remain T09, while approval/authentication/reconciliation remain T07. See T02 Validation Evidence and `docs/DEVELOPMENT_LOG.md`. |
| T03 | P0 | Create synthetic fixtures and runbooks | 1h | T02 | fixtures/, runbooks/, tests/, demo_service/Dockerfile | Synthetic HTTP 500, high-latency, and configuration-drift incidents, timestamped logs, retrieval queries, and safe runbooks exist | Pinned-container fixture, reference, runbook, and safety tests | DONE | Human review approved all nine final review checks. Three incidents, 10 linked JSONL logs, three runbooks, and 12 retrieval queries added. Full pinned-container suite: 26 passed, exit 0; Docker test-target build and `git diff --check` passed. See T03 Validation Evidence below. |
| T04 | P0 | Implement minimal local RAG ingestion and retrieval | 1.5h | T03 | rag/, docs/ | Index all three synthetic runbooks with metadata and bounded passages; repeatable SQLite FTS5/BM25 retrieval returns cited, explicitly untrusted evidence; evaluate all 12 fixture queries and record metrics. No embeddings, vectors, external services, tools, or remediation. | `pytest tests/test_rag_pipeline.py -q`; full relevant suite; measured retrieval metrics | DONE | Human acceptance recorded for the implementation and its accepted capstone limitation: baseline Precision@3 0.5833, Recall@3 1.0000 (12/12), MRR 0.8194, top-1 8/12 (66.7%), below the 70% target. Experiment 1 (MRR 0.7778, top-1 7/12) and Porter experiment 2 (P@3 0.6389, MRR 0.7917, top-1 7/12) were rejected and reverted; full evidence is in `docs/DEVELOPMENT_LOG.md`. |
| T05 | P0 | Implement the MCP server, transport, schemas, allow-list, read-only tools, validation, and audit foundation | 1.5h | T02 | mcp_servers/ | One Streamable HTTP MCP server is restricted to `app-mcp`; fixed read-only diagnostics and read tools are typed and allow-listed; closed schemas reject unknown fields and prohibited inputs; basic invocation/audit wrappers are complete. Remediation and approval database operations are not implemented in T05. | MCP contract, transport, schema, read-only, and negative tests | DONE | Human acceptance recorded after targeted evidence confirmed that the audit-failure test verifies no protected status operation executes. The reader server registers only the five approved read-only tools; application-only names are absent. Closed Pydantic output models and FastMCP `structured_output=True` expose protocol output schemas. The focused MCP suite passed 17 tests; the full suite passed 54 tests. The targeted audit-failure test passed 1 test. T09 Compose evidence remains and T01 Ollama inference remains blocked. |
| T06 | P0 | Implement supervisor/workflow plus the provider abstraction and mandatory deterministic fallback | 2h | T01, T04, T05 | app/, agents/ | Real provider interface exists; deterministic fallback is complete, labeled, and never silently selects a hosted provider | Workflow and fallback tests | DONE | T06 implements one bounded incident investigation orchestrator using the five Reader MCP tools and local RAG evidence. Strict Pydantic assessment output, provider provenance, prompt redaction, tool limits, bounded duration, malformed-output rejection, and explicit deterministic fallback are implemented. Thirteen focused tests passed and the full suite passed 67 tests. Ollama inference remains unverified and T01 remains BLOCKED. |
| T07 | P0 | Implement MCP-owned approval lifecycle, atomic consumption, and restricted approved remediation | 1.5h | T02, T05, T06 | app/, agents/, mcp_servers/ | MCP owns a private approval SQLite database with no shared application/MCP database file; application-only registration stores the operator identity and creates an opaque approval reference; MCP atomically consumes that approval and binds incident, action, parameters, and operation ID; restricted remediation execution has no duplicate application-side approval implementation. | Approval lifecycle, authorization, replay, expiry, binding, consumption, and remediation negative tests | DONE | Human acceptance scope: private approval SQLite, explicit application presentation/rejection, exact binding, atomic consumption, audit ordering, bounded demo HTTP execution, and persisted operation-status reconciliation are implemented and tested. Eighteen focused tests passed and the full suite passed 85 tests. Actual Compose reachability/restart evidence remains T09. Ollama/T01 and reporting/T08 remain outside T07. |
| T08 | P0 | Implement verification and incident report | 1h | T06, T07 | app/, agents/ | Report includes timeline, evidence, decision, and result | Report schema/E2E test | DONE | Bounded Pydantic incident reports distinguish approval, execution and verification outcomes, redact sensitive evidence, and prevent success without persisted verified success. Six focused report tests passed and the full suite passed 91 tests. |
| T09 | P0 | Integrate the three-service Docker Compose stack | 1.5h | T02, T04, T05, T06, T07, T08 | compose, scripts/ | App, demo, and MCP start and pass smoke call over internal Streamable HTTP; no public MCP endpoint or Docker socket | `docker compose config`; smoke script | DONE | Compose config and actual startup passed. Internal app-to-MCP MCP discovery/call passed, MCP-to-demo health passed, app could not resolve demo, and operation `OP-T09-RESTART-001` remained `success` after actual demo-container restart with named volume persistence. App host port 8080 and application-only HTTP execution integration are not verified by this task. T10/T11 remain blocked. |
| T10 | P0 | Implement reusable grouped P0 test suites and run mandatory E2E/security validation | 1.5h | T02, T03, T04, T05, T06, T07, T08, T09 | tests/ | Every P0 behavior in `docs/TESTING.md` is covered by grouped reusable suites; separate test functions are not required for every acceptance-test row. Suites cover approval lifecycle, authorization, audit ordering, idempotency/reconciliation, remediation uncertainty, real/fallback LLM behavior, and the mandatory E2E workflow. P1 hardening cases may be grouped or deferred, but P0 safety requirements are complete. | `pytest -q`; lint/type checks; grouped P0 suite and smoke script | DONE | Final pinned full suite passed 91 tests. T09 executable validation passed. Repeatable smoke demo passed health, MCP discovery, RAG, fallback, rejection, approval, remediation and persisted status. Real Ollama inference remains NOT VERIFIED under T01. |
| T11 | P0 | Rehearse the demo and capture evidence | 1h | T09, T10 | scripts/, docs/ | Repeatable 10-minute demo has real-LLM evidence and a clearly labeled fallback rehearsal | Demo smoke script | DONE | `python scripts/smoke_demo.py` passed with deterministic fallback labelled `DETERMINISTIC_FALLBACK`. A real Ollama run is not claimed; T01 remains BLOCKED. The repeatable procedure and recovery instructions are in `docs/DEMO_GUIDE.md`. |

## Future Work Reference

T01-T11 remain complete or explicitly blocked as recorded above. Future
integration and deployment recommendations are described separately in
[Next Phase Recommendations](docs/NEXT_PHASE_RECOMMENDATIONS.md) and
[Execution, Testing, Debugging & Integration Guide](docs/EXECUTION_AND_INTEGRATION_GUIDE.md).
This reference does not reopen or change the status of completed tasks.

## T01 Validation Evidence (2026-11-28)

T01 remains **BLOCKED**: container and MCP transport compatibility passed, but the required bounded Ollama inference could not be established or repeated. T02 implementation was separately authorized while T01 remained blocked; see T02 Validation Evidence below.

### Disposable Python containers

The following Docker builds installed the pinned direct dependencies inside disposable images only; no packages were installed on the WSL host. Both final build commands exited **0** and the import/constructor smoke checks passed.

Python 3.12.16:

```sh
docker build --pull --no-cache --tag sentinelops-t01-py312:local - <<'DOCKERFILE'
FROM python:3.12.16-slim
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN python -m pip install --quiet fastapi==0.165.0 uvicorn==0.54.0 pydantic==2.14.4 httpx==0.29.0 pytest==9.2.0 mcp==1.30.0 \
 && python -c 'import importlib.metadata as md; import fastapi, uvicorn, pydantic, httpx, pytest; from mcp.server.fastmcp import FastMCP; FastMCP("T01 smoke"); print("python=3.12.16"); print("fastapi="+fastapi.__version__); print("uvicorn="+uvicorn.__version__); print("pydantic="+pydantic.__version__); print("httpx="+httpx.__version__); print("pytest="+pytest.__version__); print("mcp="+md.version("mcp")); print("FastMCP import and construction=PASS")'
DOCKERFILE
```

Python 3.13.18:

```sh
docker build --pull --no-cache --tag sentinelops-t01-py313:local - <<'DOCKERFILE'
FROM python:3.13.18-slim
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN python -m pip install --quiet fastapi==0.165.0 uvicorn==0.54.0 pydantic==2.14.4 httpx==0.29.0 pytest==9.2.0 mcp==1.30.0 \
 && python -c 'import importlib.metadata as md; import fastapi, uvicorn, pydantic, httpx, pytest; from mcp.server.fastmcp import FastMCP; FastMCP("T01 smoke"); print("python=3.13.18"); print("fastapi="+fastapi.__version__); print("uvicorn="+uvicorn.__version__); print("pydantic="+pydantic.__version__); print("httpx="+httpx.__version__); print("pytest="+pytest.__version__); print("mcp="+md.version("mcp")); print("FastMCP import and construction=PASS")'
DOCKERFILE
```

| Runtime image | Build exit | Imports/construction | Resolved versions |
|---|---:|---|---|
| `python:3.12.16-slim` | 0 | PASS | FastAPI 0.165.0, Uvicorn 0.54.0, Pydantic 2.14.4, HTTPX 0.29.0, pytest 9.2.0, MCP 1.30.0 |
| `python:3.13.18-slim` | 0 | PASS | FastAPI 0.165.0, Uvicorn 0.54.0, Pydantic 2.14.4, HTTPX 0.29.0, pytest 9.2.0, MCP 1.30.0 |

Both images used exact-version Docker Hub tags (3.12.16 digest `sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016`; 3.13.18 digest `sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7`). The first build attempt for each exited **1** because the smoke command tried to read nonexistent `mcp.__version__` (`AttributeError`); using `importlib.metadata.version("mcp")` corrected this test-harness error, after which both builds and import checks passed. Exact interpreter checks also passed: `docker run --rm python:3.12.16-slim python --version` printed `Python 3.12.16` (exit 0), and `docker run --rm python:3.13.18-slim python --version` printed `Python 3.13.18` (exit 0).

### MCP 1.30.0 Streamable HTTP

A temporary FastMCP server exposed only a static read-only `read_only_probe` tool returning `T01_OK`. It ran in a Docker network created with `docker network create --internal sentinelops-t01-streamable-http`; there was **no host port publication**. The server used `FastMCP.streamable_http_app()` under Uvicorn, with the temporary container hostname explicitly allowed for Host validation. A separate client container used `mcp.client.streamable_http.streamablehttp_client` and `ClientSession`.

The successful test server command was:

```sh
docker run -d --name sentinelops-t01-mcp-server --network sentinelops-t01-streamable-http sentinelops-t01-py312:local python -u -c 'exec("from mcp.server.fastmcp import FastMCP\nfrom mcp.server.transport_security import TransportSecuritySettings\nimport uvicorn\nsecurity = TransportSecuritySettings(allowed_hosts=[\"sentinelops-t01-mcp-server:8000\"], allowed_origins=[\"http://sentinelops-t01-mcp-server:8000\"])\nserver = FastMCP(\"T01 Streamable HTTP smoke\", host=\"0.0.0.0\", port=8000, transport_security=security)\n@server.tool()\ndef read_only_probe() -> str:\n    return \"T01_OK\"\napp = server.streamable_http_app()\nuvicorn.run(app, host=\"0.0.0.0\", port=8000, log_level=\"info\")")'
```

The client ran in a separate container on the same internal network:

```sh
docker run --rm -i --network sentinelops-t01-streamable-http sentinelops-t01-py312:local python -
```

The exact stdin program was:

```python
import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("http://sentinelops-t01-mcp-server:8000/mcp") as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            initialized = await session.initialize()
            assert initialized.serverInfo.name == "T01 Streamable HTTP smoke"
            print("INITIALIZE=PASS server=" + initialized.serverInfo.name)
            tools = await session.list_tools()
            names = [tool.name for tool in tools.tools]
            assert "read_only_probe" in names
            print("TOOL_DISCOVERY=PASS tools=" + ",".join(names))
            result = await session.call_tool("read_only_probe", {})
            assert not result.isError and result.content and result.content[0].text == "T01_OK"
            print("TOOL_INVOCATION=PASS result=" + result.content[0].text)

asyncio.run(main())
```

It connected to `http://sentinelops-t01-mcp-server:8000/mcp`, initialized a `ClientSession`, listed the tool, invoked it, and asserted the exact result. The client command exited **0**. Network setup and cleanup commands were `docker network create --internal sentinelops-t01-streamable-http`, `docker rm -f sentinelops-t01-mcp-server`, and `docker network rm sentinelops-t01-streamable-http`.

Actual client results, exit code **0**:

```text
INITIALIZE=PASS server=T01 Streamable HTTP smoke
TOOL_DISCOVERY=PASS tools=read_only_probe
TOOL_INVOCATION=PASS result=T01_OK
```

Test-harness/API errors and corrections:

- `FastMCP.run(transport="streamable-http", host="0.0.0.0", port=8000)` exited in the server container with `TypeError: FastMCP.run() got an unexpected keyword argument 'host'`. The test was corrected to call `streamable_http_app()` and run that ASGI app with Uvicorn.
- The first client exchange received HTTP **421 Misdirected Request** because the internal test hostname was not in the default allowed-host list. The test server was configured with `TransportSecuritySettings(allowed_hosts=["sentinelops-t01-mcp-server:8000"], allowed_origins=["http://sentinelops-t01-mcp-server:8000"])`; the complete client exchange then passed.
- An initial inline one-line client script exited **1** with `SyntaxError` at `async def`; it was replaced with the equivalent Python program passed on stdin. These were harness setup errors, not protocol failures.

The temporary server container, internal network, and both test images were removed after validation. The successful exchange validates initialization, tool discovery, and invocation over actual Streamable HTTP, but does not validate Compose integration or project MCP implementation.

### Ollama bounded inference

The retained earlier inference record does not include the original request body or generation settings, so it cannot establish that an output-token limit was set. The earlier unboundedness is therefore **UNVERIFIED** for this requirement.

No bounded rerun was possible without violating the no-download constraint:

- `command -v ollama`: exit **1**, no executable found. `ollama --version` and `ollama list`: each returned command-not-found (shell exit **127**), `bash: line 1: ollama: command not found`.
- `curl --max-time 3 http://127.0.0.1:11434/api/tags`: exit **7**, HTTP status `000`, `curl: (7) Failed to connect to 127.0.0.1 port 11434`.
- No Ollama container was present. No model was downloaded and no new inference request was sent.

Previously recorded (not re-run) model observations remain historical evidence only: Ollama 0.40.19; `qwen2.5:0.5b` (397 MB) inference 36,665 ms and available memory about 3.2 GiB before / 2.9 GiB after; `qwen2.5:1.5b` (986 MB) inference 154,890 ms and available memory about 2.6 GiB after. The request prompt, output-token bound, and structured-output/schema validation are not established in the retained record. The 0.5B latency also exceeded the nominal 30-second investigation target.

**Remaining T01 blocker:** repeat one synthetic `qwen2.5:0.5b` request with an explicit output-token limit and record its prompt, settings, response, latency, and exit status when the existing Ollama model is available. Until then, do not mark T01 DONE or select a Python version as final.

## T02 Validation Evidence

T02 was separately authorized and is **DONE** after final human acceptance. All 10 final review checks passed, with actual process/container-crash recovery explicitly **NOT VERIFIED**. T01 remains blocked; T03 and T04 are complete, and T05 remains READY. The evidence below establishes focused service behavior and build/configuration checks; container-crash recovery, container-restart persistence, and full network authorization remain T09/T07 responsibilities.

The pinned Python 3.12 test image was built without pulling a base image or installing packages on the WSL host:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

The test command ran with no network, a read-only container root, a bounded temporary filesystem, and the non-root runtime UID:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_demo_service.py
```

Result: **19 passed**, exit code **0**, in 2.03 seconds. Pytest emitted one non-failing `StarletteDeprecationWarning` about HTTPX use with `starlette.testclient`. The expanded tests verify initial operation-write failure, second-transaction rollback with a SQLite trigger, persisted `failure` and `uncertain` states, structured status-read failure, status after app recreation, and that replaying an existing `in_progress` operation does not reset faults. An earlier run exposed an incorrect assertion setup in the fingerprint-conflict test; the fault was activated before a successful reset had cleared it. The test setup was corrected and the complete suite passed on rerun.

Additional validation, each exit code **0**:

```sh
docker build --pull=false --file demo_service/Dockerfile --target runtime --tag sentinelops-demo:local .
docker compose --file demo_service/compose.yaml config
```

The resolved Compose configuration has no host-published port, uses the internal-only `sentinelops-mcp-demo` network, keeps the operation database in the demo-only named volume, and enables a read-only root filesystem, dropped capabilities, and `no-new-privileges`. Compose services were not started and no persistent Compose volume was created. Separately, the runtime image was started as a disposable, network-isolated container with temporary `/tmp` and `/data` filesystems; Uvicorn started and `GET /health` returned HTTP 200 with the expected synthetic response (exit code 0).

The service now records a known second-transaction rollback as `failure` in a separate transaction. If a commit was attempted or rollback cannot be confirmed, it records `uncertain` when possible; if the stored row already confirms a committed success, post-commit verification runs before success is returned. If outcome persistence itself fails, it returns an explicit uncertain error and leaves the earlier `in_progress` record for reconciliation. A repeated request for an existing `in_progress`, `failure`, or `uncertain` operation returns its stored status and does not execute the reset again.

Review findings and remaining responsibility:

- **T02 — demo-service behavior and persistence:** Focused tests cover initial record-write failure without reset, a known second-transaction rollback persisted as `failure`, verification mismatch persisted as `uncertain`, status-read database failure, and an existing `in_progress` record remaining unresolved without replay. The `in_progress` record was seeded to model interruption after the first commit; the test did not kill a process. If SQLite is unavailable while recording an outcome, the service cannot guarantee a terminal status and preserves/returns the unresolved state rather than retrying. Actual container restart persistence remains untested and belongs to T09.
- **T07 — approval and operation reconciliation:** Implement MCP-owned approval validation/consumption, authenticated caller/approver handling, and controlled operation reconciliation. Any resume of stale `in_progress` work must validate the original authorization and operation binding; never retry blindly or create a replacement operation ID.
- **T09 — Compose/network and restart integration:** Validate the three-service network boundaries, including that the application cannot directly reach demo remediation and MCP is the only intended caller. Run actual container-restart tests using the named operation volume. The standalone Compose configuration has no published host port and an internal network, but that is not proof of full-stack authorization or restart recovery.

## T03 Validation Evidence

T03 is **DONE** after human review approved all nine final review checks: incident/log reference integrity; incident type, timestamp, and identifier consistency; relationship test coverage; required runbook sections and bounded remediation; explicit human approval; untrusted prompt-like log handling; synthetic-only data and sensitive-identifier review; unchanged T02 runtime behavior; and accurate evidence/lessons. Added three synthetic incident records (HTTP 500, high latency, configuration drift), 10 timestamped JSONL log records, three Markdown runbooks, and 12 varied retrieval queries (four per incident type). Fixture, log, query, and runbook content is marked synthetic and untrusted; runbooks recommend only the approved bounded remediation action after explicit human approval. T02 was later accepted as `DONE` after its final human review. T04 is `DONE`, and T05 remains `READY`; T01 remains blocked on bounded Ollama inference.

The test target copies the T03 corpus and tests and runs the full test directory. Build command, exit code **0**:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

Isolated test command, exit code **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

Result: **26 passed** (19 T02 service tests and 7 T03 corpus tests) in 3.21 seconds; one non-failing existing `StarletteDeprecationWarning` about HTTPX use with `starlette.testclient`. The tests check fixture shape and required incident types, UTC timestamps, complete incident/log/runbook references, query-to-section mapping, mandatory runbook sections, exclusive use of the approved action, prompt-like content marked as untrusted, and common credential/host/PII patterns.

During validation, the first run found a blank frontmatter line that the test helper did not skip; the helper was corrected. Cross-reference assertions then identified observation timestamps that did not match their source log records; the fixture timestamps were aligned. The final complete run passed. No host packages were installed. `git diff --check` passed after the final documentation edits.

## T04 Validation Evidence

T04 is **DONE** after human acceptance of the restored passage-text-only `unicode61`/BM25 baseline and its documented capstone limitation. On all 12 unchanged queries, it returns Precision@3 **0.5833**, Recall@3 **1.0000** (12/12), MRR **0.8194**, and top-1 **0.6667** (8/12), below the unchanged 70% target; the shortfall is accepted for the capstone. Title/section weighting and Porter-tokenization experiments were rejected and reverted; their measurements and query-level changes are preserved in `docs/DEVELOPMENT_LOG.md`. The small synthetic set does not establish semantic retrieval or generalization.

The test image build and focused RAG suite passed:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_rag_pipeline.py
```

The initial T04 validation and isolated experiments are documented below and in `docs/DEVELOPMENT_LOG.md`. After restoring the selected baseline, the focused suite passed **11 tests** and the complete suite passed **37 tests**, with one non-failing existing Starlette/HTTPX deprecation warning. The restoration and fresh-index evidence was reverified after Experiment 2; see the latest T04 restoration entry in `docs/DEVELOPMENT_LOG.md`. The runtime Docker stage and T02 service behavior were not modified. T05 and later tasks remain unstarted.

## Optional Extensions

| ID | Priority | Task | Effort |
|---|---|---|---|
| X01 | P2 | Persistent incident database/UI | 3h |
| X02 | P2 | Additional hosted LLM provider integration beyond the approved initial hosted-provider capability | 2h |
| X03 | P2 | Expanded Terraform AWS sandbox | 2h |
| X04 | P2 | Security agent and vulnerability enrichment | 2h |
