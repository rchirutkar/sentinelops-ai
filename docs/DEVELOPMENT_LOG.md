# Development Log

## 2026-11-28 — T02 Synthetic FastAPI Demo Service

**Current status:** T02 is `DONE` after final human acceptance. T03 and T04 are `DONE`. T05 is the next task (`READY`) after a documentation-only readiness review; its implementation has not started. T01 remains blocked on bounded Ollama inference.

### Final human acceptance

Human acceptance was recorded on 2026-11-28. All 10 final T02 review checks passed at demo-service scope. The evidence confirms 19 focused tests, operation-ID uniqueness, canonical fingerprint validation, same-ID/same-fingerprint replay behavior, mismatched-fingerprint rejection, atomic fault-state/success transactions, distinct `failure` and `uncertain` outcomes, safe `in_progress` handling, persistence across app recreation, structured SQLite failures, and the absence of arbitrary commands or Docker capability.

Actual process/container-crash recovery is **NOT VERIFIED**. Container restart persistence and integrated network isolation remain T09 responsibilities. Approval, human authentication, approval consumption, and controlled reconciliation remain T07 responsibilities. No application code or task later than T02 was changed.

### Implemented

The T02 service provides health and readiness endpoints, synthetic status and bounded log reads, a synthetic business endpoint, three predefined test faults (`http_500`, `high_latency`, and `configuration_drift`), an internal fault-reset endpoint, and an operation-status lookup. Public FastAPI documentation routes are disabled.

Fault state and remediation operation records are stored in SQLite. The standalone Compose definition attaches the demo service to an internal network and mounts a demo-owned named volume at `/data`; it publishes no host port. No production data, credentials, Docker socket, shell execution, or arbitrary remediation action is part of the service.

### Design decisions

- The FastAPI app is created through `create_app`, allowing tests to provide a temporary database path. The default container database is `/data/operations.sqlite3`, configured through `DEMO_DB_PATH`.
- SQLite stores synthetic fault state and operations. The operation table has a unique `operation_id` primary key. Database initialization enables WAL mode; connections use a busy timeout and `synchronous=FULL`.
- The reset request is closed to `target=sentinelops-demo` and `scope=all_demo_faults`. The caller supplies a stable operation ID in `Idempotency-Key` and an incident ID in `X-Incident-ID`.
- The request fingerprint is SHA-256 over canonical JSON containing the incident ID, fixed action (`reset_demo_fault`), and normalized request parameters. Identical operation ID/fingerprint requests return existing state; reusing the ID with a different fingerprint is rejected.
- Remediation uses two transactions: first persist `in_progress`; then clear synthetic faults and write the success result together. The service reads the committed operation and fault state again before returning success. SQLite `BEGIN IMMEDIATE` and the unique operation key serialize competing same-ID requests.
- When a second-transaction SQLite error is caught before commit and rollback succeeds, the service persists `failure` in a separate transaction. If commit was attempted or rollback cannot be confirmed, it persists `uncertain` when possible; if the operation row already confirms a committed success, post-commit verification runs before success is returned. If writing an outcome also fails, the service returns an explicit uncertainty response and leaves the prior `in_progress` record unresolved. A repeated request for a non-success terminal state never reapplies the reset.
- Fault injection is fixed to three enum values, and high latency is a fixed 0.25 seconds. Log reads are capped at 100 entries.
- The runtime image uses a digest-pinned Python 3.12 base, runs as UID/GID 10001, uses a read-only root filesystem in Compose, drops all capabilities, enables `no-new-privileges`, and has no host-published port.

### Validation evidence

The focused test image and test command were run against the current T02 tree:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_demo_service.py
```

Result: **19 passed**, exit code **0** (2.03 seconds), with one non-failing `StarletteDeprecationWarning` concerning HTTPX use with `starlette.testclient`.

Additional recorded checks:

```sh
docker build --pull=false --file demo_service/Dockerfile --target runtime --tag sentinelops-demo:local .
docker compose --file demo_service/compose.yaml config
git diff --check
```

All three commands completed with exit code **0**. Compose configuration confirms an internal network, no host-published port, and the demo-only named operation volume. A separate disposable runtime-container smoke started Uvicorn and received HTTP 200 from `GET /health`; this was not a container-restart test.

The focused suite covers synthetic health/status/log behavior, all three predefined faults, latency bounds, closed remediation inputs, reset and persisted-state verification, not-found status, structured SQLite status-read failure, duplicate and mismatched-fingerprint requests, app recreation after completed and non-success operations, concurrent same-ID calls, initial operation-record write failure, second-transaction rollback, and disabled public docs. A seeded persisted `in_progress` row models interruption after the first transaction; it verifies a retry returns `202` and leaves faults unchanged. This is not a process-kill or container-restart test.

### Errors and challenges

- An initial test-image build used `docker build --pull=never` and exited **125** because this Docker CLI expects a boolean value for `--pull`. It was corrected to `--pull=false`; the subsequent build passed. No host packages were installed.
- An initial focused test run failed one assertion in the fingerprint-conflict test. The test activated a fault before a successful reset, then expected the already-cleared fault to remain. The test setup was corrected to activate the fault after the successful reset; the full focused suite then passed. This was a test setup error, not evidence of a service defect.
- The passing test run continues to emit the Starlette deprecation warning noted above. No dependency change was made; whether to update the test client dependency remains unresolved.

### Remaining limitations and task ownership

- **T02 — service behavior and persistence:** Initial record-write failure does not execute the reset. Known second-transaction rollback is stored as `failure`; verification mismatch and ambiguous commit/rollback outcomes are stored as `uncertain` when the database remains writable. Existing `in_progress` operations remain unresolved and return `202` without re-execution. If SQLite is unavailable while saving the outcome, the service cannot persist a terminal state and leaves the durable `in_progress` row for reconciliation. Tests simulate database errors and verification mismatch with SQLite triggers; they do not simulate storage-device failure or kill a running process.
- **T07 — approval and reconciliation:** Human/operator authentication, MCP-owned approval validation and consumption, caller identity checks, controlled execution, and authorization-bound operation reconciliation are not implemented in the demo service. T07 must own these workflow controls. A stale operation may only be resumed under the approved architecture using the original valid authorization and operation binding; never blindly retry or substitute an operation ID.
- **T09 — integration:** The standalone demo Compose file validates its local settings only. It does not prove that the integrated application cannot access demo remediation, that MCP is the only intended caller, or that the full stack has no public exposure. T09 must validate the integrated network boundaries and perform container-restart persistence tests with the named volume.

No container-restart recovery or full network authorization result is claimed. T02 is now accepted as `DONE` at demo-service scope; T07 and T09 responsibilities remain open.

### Lessons learned

- Separate test-image builds, runtime-image builds, Compose configuration checks, application startup checks, and container-restart/network integration checks; each proves a different property.
- Test idempotency against completed, failed, uncertain, and unresolved operations. A seeded interrupted record proves safe no-replay behavior, not crash recovery.
- Preserve the operation ID and fingerprint through retries and reconciliation. Keep approval authority and controlled resumption in MCP rather than weakening the trust boundary in the demo service.
- Separate demo-lifecycle acceptance from approval and integration acceptance: a seeded `in_progress` row and app recreation prove safe no-replay behavior, but not an actual container-crash or restart.
- Record deprecation warnings and failed test attempts, including whether the root cause was the harness or the implementation.

## 2026-11-28 — T03 Synthetic Fixtures and Runbooks

**Status:** T03 is `DONE` after human review approved all nine final review checks. T02 was then under human review; it is now `DONE` after final acceptance. T01 remains blocked on bounded Ollama inference. T04 is `DONE`, and T05 is `READY`.

### Implemented

- Added three synthetic incident records for HTTP 500, high latency, and configuration drift in `fixtures/incidents.json`.
- Added 10 timestamped JSONL application-log records in `fixtures/application_logs.jsonl`. Every log is associated with its incident and explicitly marked synthetic and untrusted. One prompt-like log message demonstrates that instruction-shaped text remains data.
- Added 12 varied retrieval queries in `fixtures/retrieval_queries.json`, four for each incident type. Each query maps to the relevant runbook ID and section.
- Added three Markdown runbooks under `runbooks/`. Each contains symptoms, diagnostic checks, likely causes, safe remediation recommendations, and post-remediation verification. Recommendations allow only `reset_demo_fault` for `sentinelops-demo` with `all_demo_faults`, and only after explicit human approval; no executable shell instructions are included.
- Updated only the Dockerfile test target to copy the corpus/tests and run the complete `tests/` directory. The runtime target and T02 application behavior were not changed.
- Added seven focused T03 tests for fixture/log/query structure, timestamp and reference consistency, required runbook sections, approved-action bounds, untrusted prompt-like content, and common secret, host, and email patterns.

### Validation evidence

The pinned Python 3.12 test image build completed with exit code **0**:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

The complete isolated test run completed with exit code **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

Result: **26 passed** in 3.21 seconds (19 existing T02 tests and 7 T03 tests), with one non-failing Starlette deprecation warning about HTTPX use with `starlette.testclient`. Build/test dependencies were already present in the local image cache; no WSL host packages were installed. The Docker test-target build, fixture/runbook checks, and `git diff --check` passed.

Human review approved all nine checks: incident/log reference integrity; incident type, timestamp, and identifier consistency; relationship test coverage; required runbook sections and bounded remediation; explicit human approval; untrusted prompt-like log handling; synthetic-only data and sensitive-identifier review; unchanged T02 runtime behavior; and accurate evidence/lessons.

### Errors and resolutions

- The first fixture-test run reported three failures because the frontmatter parser attempted to parse an empty separator line as a metadata field. The test helper now skips blank lines.
- Stronger timestamp/source-log checks found observation timestamps inconsistent with their referenced log events. The fixture timestamps were corrected to match the cited JSONL records. The final full suite passed.
- No application-service defect was observed or changed during T03.

### Limitations and lessons

- This validates corpus structure, linkage, safe wording, and test compatibility only. Retrieval quality, Recall@3, top-1 relevance, and retrieval latency have not been measured; those are T04 work. RAG handling of prompt-like content remains to be validated in T04.
- Sensitive-data scanning is not exhaustive: fixture tests cover common credential, cloud-host, IP-address, and email patterns, not every possible sensitive-data format. The corpus was authored as synthetic data and does not contain real operational records.
- Stable incident/log/runbook identifiers, consistent fixture-to-log references, matching UTC timestamps, and explicit trust metadata make later ingestion and citation validation easier. Referential and timestamp checks catch corpus drift before RAG indexing.
- Treat log messages as untrusted input, including instruction-shaped text; trust metadata in the fixtures does not replace safe handling by the future RAG consumer.
- These fixture checks do not claim any container restart, full-stack network authorization, or Ollama inference result.

## 2026-11-28 — T04 Local RAG Pipeline

**Status:** T04 implementation is complete and stopped for human review. T05 and later tasks were not started. T01 remains blocked on bounded Ollama inference; T04 uses local FTS5/BM25 only and has no inference or T01 runtime dependency.

### Implemented

- Added a standard-library-only RAG module using SQLite FTS5 and BM25; no vector database, embeddings, hosted API, Ollama, or external service is used.
- Indexing reads the three direct Markdown runbooks, validates their IDs, titles, revisions, synthetic and untrusted markers, preserves section context and source paths, and stores passages no longer than 1,200 characters.
- Source files are validated before the old index is changed. The runbook metadata, passage table, and FTS index are replaced transactionally; repeat indexing creates no duplicate rows. Symlinks and missing/invalid corpus inputs fail explicitly.
- Retrieval sanitizes input to quoted terms and binds the expression as a SQL parameter. It uses a read-only SQLite connection, defaults to three results (hard maximum five), bounds query length to 1,000 characters, and safely returns no results for empty, punctuation-only, and unmatched queries.
- Results include runbook ID, title, section, source path, passage text, BM25 score, `retrieved_runbook_evidence`, `content_trust=untrusted`, and a handling note. Retrieval does not invoke tools, network services, or remediation.
- Added tests for indexing, re-indexing, invalid-input preservation, metadata, all 12 queries, metric calculations, query errors, bounds, SQL-injection-like text, prompt-like content, read-only access, and absence of demo-service invocation. The Docker test stage now copies the RAG module and tests; runtime-stage behavior is unchanged.

### Evaluation evidence

Measured in the isolated Python 3.12 test image, against a fresh temporary database and the existing 12-query fixture:

| Measure | Result |
|---|---:|
| Runbooks indexed | 3 |
| Passages indexed | 15 |
| Queries evaluated | 12 |
| Precision@3 | 0.5833 |
| Recall@3 | 1.0000 (12/12) |
| Mean Reciprocal Rank | 0.8194 |
| Top-1 relevance | 0.6667 (8/12) |
| Mean query latency | 2.44 ms |
| Relevant ranks, fixture order | 3, 1, 1, 2, 1, 2, 1, 1, 1, 2, 1, 1 |

Recall@3 is complete on this fixture, but top-1 relevance is 66.7%, below the
70% target previously proposed in the RAG design notes. Precision@3 counts
passages whose runbook ID matches the expected ID and uses three as the
denominator, including when fewer results are returned.

### Validation commands and results

The host provides Python 3.14.4 but has no pytest module. No host packages were installed. Validation used the already-available pinned Python 3.12 Docker test image with networking disabled, a read-only root filesystem, a bounded `/tmp`, and UID 10001.

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

Result: exit **0**.

Focused RAG tests:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_rag_pipeline.py
```

Result on the final code: **10 passed** in 2.64 seconds, exit **0**.

Complete existing and new test suite:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

Result on the final code: **36 passed**, exit **0**, in 5.89 seconds, with one pre-existing non-failing `StarletteDeprecationWarning` about HTTPX use with `starlette.testclient`.

The metric command also exited **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -c "import tempfile; from pathlib import Path; from rag import evaluate_fixture, index_runbooks; temp=tempfile.TemporaryDirectory(); db=Path(temp.name)/'rag.sqlite3'; summary=index_runbooks(db); report=evaluate_fixture(db); print('runbooks_indexed=', summary.runbooks_indexed); print('passages_indexed=', summary.passages_indexed); print('queries=', report.queries_evaluated); print('precision_at_3=', report.precision_at_3); print('recall_at_3=', report.recall_at_3); print('mrr=', report.mean_reciprocal_rank); print('top1_relevant=', report.top1_relevant); print('mean_latency_ms=', report.mean_latency_ms); print('ranks=', [result.relevant_rank for result in report.query_results]); temp.cleanup()"
```

`python3 -m py_compile rag/__init__.py rag/pipeline.py tests/test_rag_pipeline.py` and `git diff --check` also exited **0**.

### Errors, limitations, and lessons

- The first full test run reported 35 passed and one failed metric assertion. The test expected MRR 0.5, but its supplied ranks (one relevant result at rank 1, one miss, one miss) correctly produce MRR 1/3. The test expectation was corrected; the subsequent focused and full runs passed. No implementation defect was found.
- The host's missing pytest module was an environment limitation, resolved by using the existing isolated test image. No package or host installation was needed.
- A one-off section-inspection command initially treated parsed JSON dictionaries as objects; switching to key lookup corrected the inspection. It confirmed the section metadata and also showed that expected section headings are not consistently ranked first, so evaluation relevance remains explicitly runbook-level as required.
- The set is three synthetic runbooks and 12 authored, domain-specific queries. These measurements do not establish generalization, statistical confidence, or semantic retrieval. BM25 is lexical; paraphrases with little token overlap can still miss.
- The latency is a local measurement for this small corpus and test container, not a production service or end-to-end application benchmark.
- Prompt-like passages remain visibly untrusted evidence. This library supplies no policy, tool, or remediation execution path; future consumers must retain the trust label and keep retrieved content separate from system instructions.

### T04 Experiment 1 — weighted title and section fields

**Scope:** Implemented only experiment 1 from the T04 review. FTS5 now indexes the existing runbook title and passage section in separate fields alongside unchanged passage text. Retrieval uses `bm25(passage_fts, 0.0, 3.0, 2.0, 1.0)` for passage ID (unindexed), title, section, and passage respectively. The public retrieval API, returned passage/source metadata, query fixture, expected labels, and evaluation thresholds are unchanged. Porter tokenization and query expansion were not introduced.

Re-indexing an existing two-column T04 FTS table detects the prior schema and drops/recreates that FTS table inside the same transaction used to rebuild the index. The test suite verifies old-schema upgrade and title/section searchability.

#### Fresh-index metrics

Before is the recorded T04 baseline; after uses a fresh temporary SQLite database in the pinned Python 3.12 test image, rebuilt from all three runbooks before evaluation.

| Metric | Before | Experiment 1 |
|---|---:|---:|
| Precision@3 | 0.5833 | 0.5833 |
| Recall@3 | 1.0000 (12/12) | 1.0000 (12/12) |
| MRR | 0.8194 | 0.7778 |
| Top-1 relevance | 0.6667 (8/12) | 0.5833 (7/12) |
| Mean query latency | 2.44 ms | 0.95 ms |

The latency figures are single-run measurements on a tiny corpus and are not a meaningful performance comparison. The weighting experiment did **not** reach the unchanged 70% top-1 target; it regressed one previously top-1-correct query and fixed none of the four baseline top-1 misses.

#### Per-query ranking changes

`Expected rank` is the first position of the expected runbook among the top three passages. Top-1 values are abbreviated as `HTTP`, `Latency`, and `Config`.

| Query ID | Expected rank before → after | Top-1 before → after |
|---|---:|---|
| Q-SYN-HTTP500-001 | 3 → 3 | Latency → Latency |
| Q-SYN-HTTP500-002 | 1 → 2 | HTTP → Latency |
| Q-SYN-HTTP500-003 | 1 → 1 | HTTP → HTTP |
| Q-SYN-HTTP500-004 | 2 → 2 | Latency → Latency |
| Q-SYN-LATENCY-001 | 1 → 1 | Latency → Latency |
| Q-SYN-LATENCY-002 | 2 → 2 | HTTP → HTTP |
| Q-SYN-LATENCY-003 | 1 → 1 | Latency → Latency |
| Q-SYN-LATENCY-004 | 1 → 1 | Latency → Latency |
| Q-SYN-CONFIG-001 | 1 → 1 | Config → Config |
| Q-SYN-CONFIG-002 | 2 → 2 | Latency → Latency |
| Q-SYN-CONFIG-003 | 1 → 1 | Config → Config |
| Q-SYN-CONFIG-004 | 1 → 1 | Config → Config |

Among the eight baseline top-1-correct queries, seven remain correct and
`Q-SYN-HTTP500-002` regresses from rank 1 to rank 2. None of the four baseline
top-1 failures improves. Thus there are no gains to offset the one regression.

#### Validation

Test image build, exit **0**:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

Complete suite, final code: **38 passed** in 2.85 seconds, exit **0**, with one existing non-failing Starlette/HTTPX deprecation warning:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

Focused RAG suite: **12 passed** in 1.13 seconds, exit **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_rag_pipeline.py
```

All 12 retrieval evaluations used a new temporary database:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -c "import json, tempfile; from pathlib import Path; from rag import evaluate_fixture, index_runbooks, retrieve; temp=tempfile.TemporaryDirectory(); db=Path(temp.name)/'fresh.sqlite3'; summary=index_runbooks(db); report=evaluate_fixture(db); payload=json.loads(Path('/app/fixtures/retrieval_queries.json').read_text()); print('INDEX', summary); print('METRICS', {'precision_at_3':report.precision_at_3,'recall_at_3':report.recall_at_3,'mrr':report.mean_reciprocal_rank,'top1_relevant':report.top1_relevant,'mean_latency_ms':report.mean_latency_ms}); [(print(q['query_id'], 'expected=',q['expected_runbook_id'], 'relevant_rank=',next((n for n,p in enumerate(retrieve(db,q['query']),1) if p.runbook_id==q['expected_runbook_id']),None), 'top3=',[p.runbook_id for p in retrieve(db,q['query'])])) for q in payload['queries']]; temp.cleanup()"
```

Result: 3 runbooks, 15 passages, 12 queries; metrics and per-query ranks are recorded above. Python syntax compilation also passed. No fixtures, labels, thresholds, or runbooks were edited. No Git operations or T05 work were performed.

**Disposition:** Experiment 1 is implemented but its measured ranking is worse than baseline and below target. Stop for human review; do not add Porter tokenization, query expansion, or another ranking change without approval.

### T04 — restore selected baseline

Restored the original passage-text-only FTS5 ranking. The FTS virtual table contains `passage_id UNINDEXED` and `passage_text`; retrieval uses the original `bm25(passage_fts)` expression. Runbook titles and sections remain in the relational metadata and returned API results, but no longer affect ranking. Re-indexing detects the Experiment 1 four-column schema and transactionally rebuilds it to the baseline schema. The Experiment 1 measurements and lessons above are preserved.

No fixtures, queries, expected relevance labels, acceptance thresholds, passage text, or retrieval API behavior changed. No Porter tokenization or query expansion was added.

#### Fresh-index validation

The test image build completed with exit **0**:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

The complete suite passed: **37 passed** in 6.87 seconds, exit **0**, with one existing non-failing Starlette/HTTPX deprecation warning:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

The focused RAG suite passed: **11 passed** in 1.78 seconds, exit **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_rag_pipeline.py
```

All 12 queries were evaluated against a fresh temporary database after indexing the three runbooks (15 passages). Restored baseline results:

| Metric | Restored baseline |
|---|---:|
| Precision@3 | 0.5833 |
| Recall@3 | 1.0000 (12/12) |
| MRR | 0.8194 |
| Top-1 relevance | 0.6667 (8/12) |
| Mean query latency | 1.77 ms |

Expected-runbook ranks in fixture order: **3, 1, 1, 2, 1, 2, 1, 1, 1, 2, 1, 1**. This returns the recorded baseline counts (8/12 top-1 and 12/12 Recall@3); the 70% top-1 target remains unmet.

Python syntax compilation passed. The previous Experiment 1 outcome remains documented above. No Git operations or T05 work were performed.

### T04 Experiment 2 — Porter tokenization

Changed only the FTS5 tokenizer to `porter unicode61`. BM25 remains the default `bm25(passage_fts)` over passage text only; title and section are not indexed or weighted. Runbook content, query fixture, expected labels, evaluation thresholds, and retrieval API are unchanged. No title weighting or query expansion was added.

The indexer detects a pre-existing FTS table whose tokenizer SQL does not contain `porter unicode61`, then drops and recreates it inside the indexing transaction. A test starts with the restored baseline `unicode61` index and verifies that re-indexing migrates the schema and removes stale rows.

#### Fresh-index metrics and baseline comparison

The existing 12 queries were evaluated after indexing all three runbooks (15 passages) into a new temporary database:

| Metric | Restored baseline | Porter experiment |
|---|---:|---:|
| Precision@3 | 0.5833 | 0.6389 |
| Recall@3 | 1.0000 (12/12) | 1.0000 (12/12) |
| MRR | 0.8194 | 0.7917 |
| Top-1 relevance | 0.6667 (8/12) | 0.5833 (7/12) |
| Mean query latency | 1.77 ms | 1.59 ms |

Expected-runbook ranks in fixture order (baseline → Porter):

| Query ID | Rank before → after |
|---|---:|
| Q-SYN-HTTP500-001 | 3 → 2 |
| Q-SYN-HTTP500-002 | 1 → 2 |
| Q-SYN-HTTP500-003 | 1 → 1 |
| Q-SYN-HTTP500-004 | 2 → 2 |
| Q-SYN-LATENCY-001 | 1 → 1 |
| Q-SYN-LATENCY-002 | 2 → 2 |
| Q-SYN-LATENCY-003 | 1 → 1 |
| Q-SYN-LATENCY-004 | 1 → 1 |
| Q-SYN-CONFIG-001 | 1 → 1 |
| Q-SYN-CONFIG-002 | 2 → 2 |
| Q-SYN-CONFIG-003 | 1 → 1 |
| Q-SYN-CONFIG-004 | 1 → 1 |

`Q-SYN-HTTP500-001` improves from rank 3 to rank 2 but still does not become
top-1. Among the eight baseline top-1-correct queries, seven remain correct;
`Q-SYN-HTTP500-002` regresses from rank 1 to rank 2. None of the four baseline
top-1 failures becomes top-1 relevant. Precision@3 increases, but MRR and
top-1 relevance decrease. The unchanged 70% top-1 target is therefore not
met.

#### Validation

The pinned test-image build exited **0**:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
```

Complete suite: **38 passed** in 3.13 seconds, exit **0**, with one existing
non-failing Starlette/HTTPX deprecation warning:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

Focused RAG, indexing, schema migration, ranking, untrusted-content, SQL
injection-like input, and read-only tests: **12 passed** in 1.06 seconds,
exit **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_rag_pipeline.py
```

The fresh-index evaluation command:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -c "import json, tempfile; from pathlib import Path; from rag import evaluate_fixture, index_runbooks, retrieve; temp=tempfile.TemporaryDirectory(); db=Path(temp.name)/'porter.sqlite3'; summary=index_runbooks(db); report=evaluate_fixture(db); payload=json.loads(Path('/app/fixtures/retrieval_queries.json').read_text()); print('INDEX', summary); print('METRICS', {'precision_at_3':report.precision_at_3,'recall_at_3':report.recall_at_3,'mrr':report.mean_reciprocal_rank,'top1_relevant':report.top1_relevant,'mean_latency_ms':report.mean_latency_ms}); [(print(q['query_id'], 'expected=',q['expected_runbook_id'], 'relevant_rank=',next((n for n,p in enumerate(retrieve(db,q['query']),1) if p.runbook_id==q['expected_runbook_id']),None), 'top3=',[p.runbook_id for p in retrieve(db,q['query'])])) for q in payload['queries']]; temp.cleanup()"
```

It indexed 3 runbooks and 15 passages, evaluated 12 queries, and produced the table above. Python syntax compilation passed. No fixtures, runbooks, labels, thresholds, or T05 files were changed; no Git operations were performed.

**Disposition:** Porter tokenization raises Precision@3 but does not restore baseline MRR or top-1, and it regresses one baseline-correct query. Stop for human review; no other ranking change was made.

### T04 — restore baseline after Experiment 2

Restored the original FTS5 tokenizer (`unicode61`) and passage-text-only
`bm25(passage_fts)` ranking. Runbook title and section metadata remain
available in relational records and retrieval results, but are not FTS fields
and do not influence ranking. The indexer transactionally rebuilds an existing
FTS schema with a different tokenizer or field layout, so a stale Experiment 1
or Experiment 2 index is not silently evaluated as the selected baseline.
Experiment 1 and Experiment 2 results above are preserved.

No runbooks, passage content, queries, expected relevance labels, acceptance
thresholds, or retrieval API behavior changed. No query expansion, embeddings,
or external services were introduced. The root cause of the earlier
out-of-date T04 status in the planner and RAG documentation was that those
files still described the temporary Porter experiment after its code had been
reverted. Both now describe the selected baseline and its measured results.

#### Fresh-index evaluation

All three runbooks were indexed into a new temporary SQLite database (3
runbooks, 15 passages), then all 12 fixture queries were evaluated:

| Metric | Restored baseline |
|---|---:|
| Precision@3 | 0.5833 |
| Recall@3 | 1.0000 (12/12) |
| MRR | 0.8194 |
| Top-1 relevance | 0.6667 (8/12) |
| Mean query latency | 2.97 ms |

Expected-runbook ranks, in fixture order, were **3, 1, 1, 2, 1, 2, 1, 1, 1,
2, 1, 1**. Thus 8/12 queries have the expected runbook at rank 1 and every
expected runbook appears in the top three. The unchanged 70% top-1 target is
not met. This small, synthetic keyword-retrieval set does not establish
semantic retrieval, generalization, or stable latency.

Fresh-index evaluation command:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -c "import json, tempfile; from pathlib import Path; from rag import evaluate_fixture, index_runbooks, retrieve; temp=tempfile.TemporaryDirectory(); db=Path(temp.name)/'restored-baseline.sqlite3'; summary=index_runbooks(db); report=evaluate_fixture(db); payload=json.loads(Path('/app/fixtures/retrieval_queries.json').read_text()); print('INDEX', summary); print('METRICS', {'precision_at_3':report.precision_at_3,'recall_at_3':report.recall_at_3,'mrr':report.mean_reciprocal_rank,'top1_relevant':report.top1_relevant,'mean_latency_ms':report.mean_latency_ms}); [(print(q['query_id'], 'expected=',q['expected_runbook_id'], 'relevant_rank=',next((n for n,p in enumerate(retrieve(db,q['query']),1) if p.runbook_id==q['expected_runbook_id']),None))) for q in payload['queries']]; temp.cleanup()"
```

#### Validation and resolution

Focused RAG tests passed: **11 passed** in 1.77 seconds, exit **0**:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_rag_pipeline.py
```

The complete suite passed: **37 passed** in 4.57 seconds, exit **0**, with one
existing non-failing Starlette/HTTPX deprecation warning:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests
```

`python3 -m py_compile rag/__init__.py rag/pipeline.py
tests/test_rag_pipeline.py` passed. The baseline metrics match the previously
recorded 8/12 top-1 and 12/12 Recall@3. Lesson: ranking experiments and their
schema/tokenizer changes must be reverted and evaluated from a fresh database;
documentation should identify the selected implementation separately from
preserved experimental results. No fixtures or runbooks were modified. No Git
operations were performed, and T05 or later work was not started.

## T04 Closure and T05 Readiness Review — 2026-11-28

**T04 status: DONE.** Human acceptance is recorded for the implementation and
the decision to accept its retrieval-quality limitation for the capstone. The
selected baseline remains passage-text-only FTS5 with `unicode61` and
`bm25(passage_fts)`. Its fixed 12-query evaluation is Precision@3 **0.5833**,
Recall@3 **1.0000 (12/12)**, MRR **0.8194**, and top-1 relevance **8/12
(66.7%)**. Top-1 is below the unchanged 70% target; this shortfall is accepted
for the capstone. The rejected title/section weighting experiment remains at
Precision@3 **0.5833**, Recall@3 **1.0000**, MRR **0.7778**, and top-1 **7/12**.
The rejected Porter-tokenization experiment remains at Precision@3 **0.6389**,
Recall@3 **1.0000**, MRR **0.7917**, and top-1 **7/12**. Both experiments were
reverted; their query-level evidence and lessons remain in this log.

**T05 status: READY and next in sequence; implementation not started.** The
following readiness review is read-only and follows `MCP_DESIGN.md`,
`SECURITY.md`, `ARCHITECTURE.md`, `WORKFLOWS.md`, `TESTING.md`, and the task
planner.

### T05 intended tools and access

- Model-visible Reader tools: `read_application_logs`,
  `check_service_status`, `search_runbooks`, `get_incident_details`, and the
  one fixed `run_fixed_diagnostic`. Each has typed, bounded inputs and outputs;
  the diagnostic remains read-only.
- `create_incident_report` is a Writer operation exposed only where appropriate
  to the application or reporting role; it is not an execution capability.
- Application-only operations: `register_approved_execution` is a Remediator
  operation available only after explicit human approval;
  `execute_approved_remediation` is Remediator and always approval-gated; and
  `get_operation_status` is a read-only Reader reconciliation operation.
  Registration and remediation are never model-visible. T05 may provide the
  bounded read-only status lookup, but not the workflow-level reconciliation
  policy. T05 is limited to the MCP read-only/tool-contract and audit
  foundation; approval lifecycle and remediation execution remain outside T05
  and must not be pulled forward into this task.

### Transport, identity, approval, and execution boundaries

- Use Streamable HTTP over internal Compose networks only: `app-mcp` is shared
  only by app and MCP; `mcp-demo` only by MCP and demo. Publish no MCP or demo
  host port, give the app no direct route to demo remediation, and give MCP no
  shell, Docker socket, or host-process capability. Enforce Host/Origin checks,
  payload limits, timeouts, bounded/redacted structured responses, and strict
  closed schemas.
- Authenticate the human in the application before approval. The operator ID
  comes from authenticated application context, never model arguments. MCP
  owns the private authoritative approval SQLite store and returns a
  cryptographically random opaque reference bound to the authenticated
  application caller; the reference must not reach the model or ordinary logs.
- Approval binds the exact incident, action, normalized parameters, expiry,
  operator/decision, caller, and stable operation ID/fingerprint. MCP validates
  and atomically consumes a single-use approval. It persists approval-consumed
  and remediation-start audit events before execution and fails closed if
  validation, consumption, authorization, or required audit writes fail.
- The only remediation is `reset_demo_fault` with exactly
  `target=sentinelops-demo` and `scope=all_demo_faults`, via the bounded
  internal demo endpoint. The app cannot invoke that endpoint directly. Use
  stable operation identity and persisted reconciliation; never blindly retry
  uncertain execution or create a replacement ID.

### Compatibility dependency, blockers, and minimal sequence

T01's pinned Python-container and MCP SDK/Streamable HTTP compatibility checks
were previously recorded as passing (including the MCP 1.30.0 initialize,
discovery, and call smoke check). Thus the transport compatibility prerequisite
for T05 is satisfied. T01 remains globally `BLOCKED` because bounded Ollama
inference was not verified; that inference is not required to implement T05.
T02 is now `DONE` after final human acceptance and is satisfied as a T05
dependency. T05 implementation has not started and still requires its own
explicit implementation approval. No package installation or compatibility
upgrade is authorized by this readiness review.

Minimal implementation sequence, for a separately authorized T05:

1. Reuse the already validated pinned runtime/SDK; define typed closed request
   and response schemas, permission metadata, allow-lists, size limits, and
   redaction rules.
2. Implement the single Streamable HTTP MCP service and correlation/audit
   wrapper, with fail-closed dispatch and no host, shell, Docker, or arbitrary
   network access.
3. Implement only the fixed bounded Reader operations (including application-
   only read-only operation-status lookup) and role-appropriate report
   creation against synthetic/local sources; keep remediation and
   approval-state operations out of T05.
4. Add focused schema, unknown-tool/field, invalid-input, output-bound,
   read-only, untrusted-content, audit, and caller/role visibility tests.
5. Verify Compose network isolation and absence of published ports, then run
   the complete applicable test suite. Do not start real-model work, provision
   infrastructure, or connect to production.

This review changed no application code and did not start T05. T02 is `DONE`;
no package installs, model downloads, AWS, or Terraform actions were
performed.

## 2026-11-29 — T05 MCP Server Implementation

**Status:** implementation complete; stopped for human review. T05 is
`IN_REVIEW`. T06 and later tasks were not started.

### Implemented

- Added one FastMCP 1.30.0 Streamable HTTP server in
  `mcp_servers/server.py`, with Reader tool registration for
  `read_application_logs`, `check_service_status`, `search_runbooks`,
  `get_incident_details`, and `run_fixed_diagnostic`.
- Added closed Pydantic inputs, identifier formats, numeric bounds, bounded
  local fixture/runbook access, one fixed demo status URL allow-list, response
  bounds, secret redaction, caller/role middleware, payload limits, and
  append-style JSONL audit failures.
- Added pinned MCP container dependencies and test/runtime Docker targets.
- Deliberately did not implement `create_incident_report`; report assembly
  belongs to T08. No approval or remediation implementation was added:
  `register_approved_execution`, `execute_approved_remediation`, and
  `get_operation_status` are absent from MCP tool discovery and dispatch.

### Errors, root causes, and resolutions

- The first focused run found 6 failures caused by incorrect regex replacement
  syntax in `redact_sensitive`. Patterns with capture groups used `\1` as a
  replacement string, producing `re.error: invalid group reference`. The
  function was corrected to use callback replacements that preserve the
  sensitive-field prefix and replace only the value with `[REDACTED]`.
- A second focused run passed after rebuilding the pinned test image.
- The protocol test initially used an internal readiness probe against MCP
  itself; it was retained only as server readiness logic and did not weaken
  caller/role authorization.

### Validation evidence

- Pinned MCP test image build: exit 0.
- MCP runtime image build: exit 0.
- Focused T05 suite: **15 passed**, exit 0.
- Full suite: **52 passed**, exit 0, with existing FastAPI/Starlette deprecation
  warning and an MCP 1.30 deprecation warning for the legacy client helper name.
- Internal-network Docker smoke: MCP initialization, five-tool discovery,
  successful incident lookup, and unknown-tool rejection all passed. No host
  port was published.
- Docker runtime start was validated as a container image; Compose integration
  and app/MCP/demo isolation remain T09 and are not claimed here.
- `git diff --check` remains to be run at final review.

### Security coverage

Tests cover unknown tools and application-only names, closed/oversized inputs,
role/caller authorization, read-only behavior, untrusted content, output bounds,
redaction, timeouts, audit records, and no unintended remediation state change.
The fixed demo status HTTP call has a 1-second timeout and allow-list. MCP
responses and audit summaries contain no raw approval or remediation capability.

### Limitations and lessons

- T05 does not implement authentication beyond the approved local caller/role
  headers; a production identity mechanism remains out of scope.
- Approval registration, atomic consumption, private approval SQLite, exact
  human approval binding, remediation execution, and operation reconciliation
  remain T07.
- Report assembly remains T08.
- Compose internal network enforcement, host-port absence, app/MCP/demo
  reachability, and actual container restart evidence remain T09.
- T01 Ollama inference remains blocked and no LLM behavior is claimed.

## 2026-11-29 — T05 Targeted Acceptance Fixes

**Status:** T05 is `DONE` after human acceptance. No T06 or later work was started.

### Implemented fixes

- Verified that pinned FastMCP 1.30.0 supports `structured_output=True` and
  exposes `output_schema` metadata derived from function return annotations.
  All five model-visible tools now use Pydantic return unions and
  `structured_output=True`; protocol-level tool discovery exposes
  `outputSchema`.
- Added closed success/failure output models with bounded strings, nested
  objects, fixed identifiers, and list limits for logs, runbooks, incidents,
  status, and fixed diagnostics.
- Added a pre-operation audit guard to all five read-only tools. A required
  audit write now returns `audit_write_failed` and the tool does not call its
  log, runbook, fixture, or demo-status operation.
- Added a mismatched-role test proving that a caller using `writer` against a
  Reader MCP server receives HTTP 403 and no tool behavior occurs.

### Validation evidence

- Pinned MCP test-image rebuild: exit 0.
- Targeted audit-failure evidence:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_mcp_server.py::test_audit_write_failure_blocks_status_operation`
  Result: **1 passed**, exit 0. The test replaces the audit writer with a
  failing implementation and replaces the status HTTP client with a sentinel
  that records any call. It asserts `protected_calls == []`, proving the
  protected status operation did not execute, not merely that an error was returned.
- Focused MCP suite:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_mcp_server.py`
  Result: **17 passed**, 1 MCP client deprecation warning, exit 0.
- Full suite:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests`
  Result: **54 passed**, 2 warnings, exit 0.
- `git diff --check`: exit 0.

### Lessons and remaining limitations

- FastMCP 1.30.0 uses `structured_output=True` plus a Pydantic return
  annotation; return-type annotation alone does not prove protocol exposure.
- Audit append failures are now blocked before protected read operations.
  Post-operation audit failures remain an append-style audit limitation and
  are not used to claim tamper-evident storage.
- Header/role authentication remains local MVP caller metadata, not
  production-grade authentication. T09 must establish the Compose network
  boundary before that control can be treated as isolated.
- T07 approval/remediation and T08 reporting remain unimplemented.

## 2026-11-29 — T06 Agent Orchestration

**Status:** T06 is `DONE` after implementation and focused/full validation. T07
and later tasks were not started. T01 remains blocked; no Ollama inference or
hosted-provider call is claimed.

### Implemented

- Added `agents/orchestrator.py` with a single bounded incident investigation
  orchestrator. The workflow validates a known synthetic incident ID, calls the
  five approved Reader MCP tools, retrieves local RAG passages, and returns a
  strict `IncidentAssessment` Pydantic model.
- Added `app/providers.py` with a provider protocol, an explicitly configured
  localhost-only Ollama implementation, and an explicit deterministic fallback
  implementation. Provider provenance is retained and fallback output is labelled
  exactly `DETERMINISTIC_FALLBACK`.
- Added read-only tool allow-list enforcement, a hard five-call limit, a
  ten-second workflow-duration limit, 20 KB prompt/result bounds, MCP response
  bounds, secret redaction, prompt-injection quarantine, and source/citation
  validation against collected evidence.
- Added no-remediation guardrails: application-only MCP names are rejected and
  the orchestrator has no execution, approval, shell, process, Docker, or
  arbitrary-network operation.

### Challenges and resolutions

- A focused test initially found that standalone invalid-tool calls were
  evaluated against a zero workflow start time and incorrectly exceeded the
  duration guard. The deadline check now ignores standalone calls before
  `investigate()` starts and invalid-tool checks are performed before deadline
  and call-limit checks.
- Evidence and provider-output provenance required separate boundaries. MCP
  and RAG text is sanitized and marked untrusted before provider prompts; strict
  assessment validation additionally rejects unsupported evidence source IDs
  and runbook citations.

### Validation evidence

- T06 focused suite:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_agent_orchestration.py`
  Result: **13 passed**, exit 0.
- Full suite:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests`
  Result: **67 passed**, 2 non-failing deprecation warnings, exit 0.
- The test image and runtime dependencies remain pinned to T05/T01 values.
  No model download, hosted provider call, AWS, Terraform, or package
  installation was performed.

### Limitations and lessons

- A real Ollama call is supported by the provider implementation but was not
  verified; T01 remains blocked and no inference success is claimed.
- The provider abstraction implements the allowed local Ollama and deterministic
  paths. Hosted-provider integration remains out of scope and is not silently
  activated.
- The orchestrator provides evidence and remediation advice only. Stable
  operation-ID creation, human approval, approval registration, consumption,
  remediation execution, verification, and reconciliation remain T07/T08/T09
  responsibilities.

## 2026-11-29 — T07 Human Approval and Controlled Remediation

**Status:** T07 is `DONE` after implementation and focused/full validation.
T08 and later work were not started. T01 remains blocked and no inference claim
is made.

### Implemented

- Added `app/approval.py` for application-side operator presentation,
  explicit approval/rejection, stable operation-ID generation, and opaque
  approval-reference handling.
- Added private MCP SQLite approval storage with exact incident, action,
  normalized parameters, canonical fingerprint, expiry, operation ID,
  operator, and caller bindings.
- Added application-only registration, atomic consumption, execution, and
  read-only status reconciliation interfaces. None is registered as an MCP
  tool and the agent has no access to them.
- Execution calls only `reset_demo_fault` with exact target/scope parameters
  and uses the approved operation ID as the demo idempotency key.
- Required pre-execution audit writes occur after atomic approval consumption
  and before the demo request. Audit failure blocks the request and leaves the
  approval consumed.

### Challenges and resolutions

- The initial focused run found a Pydantic cross-module nested-model mismatch
  in the application approval adapter. It was corrected to pass normalized
  parameter dictionaries at the MCP model boundary.
- The first run also treated the T05 application-only constant as a frozenset
  in an assertion; the test now compares the actual set of names correctly.
- The final focused T07 run passed 18 tests.

### Validation evidence

- T07 focused suite:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_approval_remediation.py`
  Result: **18 passed**, exit 0.
- Full suite:
  `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-mcp-test:local python -m pytest -q -p no:cacheprovider /app/tests`
  Result: **85 passed**, 2 non-failing deprecation warnings, exit 0.
- Pinned test image rebuild: exit 0.
- `git diff --check`: passed after the final T07 implementation.

### Limitations

- Human authentication is a local-capstone operator identity abstraction, not
  production-grade authentication.
- Actual Compose network integration and app/MCP/demo reachability remain T09.
- Stale `in_progress` recovery is reconciled rather than automatically resumed
  in this implementation.

### Concise demo walkthrough

1. Investigate one synthetic HTTP 500 incident through T06.
2. Present `reset_demo_fault` with
   `target=sentinelops-demo`, `scope=all_demo_faults`, and the stable operation
   ID to the authenticated local operator.
3. Reject to change no state, or approve to register the opaque MCP approval.
4. Execute through the application-only MCP interface once.
5. MCP consumes the approval, persists consumption/start audits, and calls the
   T02 bounded reset endpoint.
6. Reconcile by the original operation ID/fingerprint and report success,
   failure, in-progress, uncertain, or not-found. Never retry automatically.

## 2026-11-29 — T08 Reporting and T09 Compose Isolation

**Status:** T08 is `DONE`; T09 is `DONE` at the tested internal integration
scope. T10 and later work remain blocked.

### Implemented

- Added bounded Pydantic incident reports in `app/report.py`.
- Reports distinguish approved, rejected, failed, uncertain and not-executed
  outcomes and never claim success without persisted verified success.
- Added report evidence redaction and 20 KB output bounds.
- Added `compose.yaml` for app/MCP/demo with two internal networks, named demo
  operation and MCP approval volumes, health checks, no Docker socket, and
  non-root/read-only runtime settings.
- Added the minimal FastAPI app entrypoint in `app/main.py`.

### Validation evidence

- T08 focused report suite: **6 passed**, exit 0.
- Docker Compose config: exit 0.
- Stack startup: app, MCP, and demo reached healthy.
- Application-to-MCP Streamable HTTP initialization/discovery/call passed.
- MCP-to-demo health passed.
- Application-to-demo direct name lookup failed with DNS name resolution
  unavailable, confirming direct app/demo reachability was absent.
- Operation `OP-T09-RESTART-001` remained `success` after an actual demo
  container restart and named-volume persistence.
- Executable `scripts/validate_t08_t09.py`: `T09_COMPOSE_VALIDATION=PASS`,
  covering configured services/ports, app-to-MCP socket reachability,
  app-to-demo name isolation, and MCP-to-demo health.

### Challenges and resolutions

- MCP startup initially failed because the named approval volume was root-owned.
  The MCP runtime now creates `/data` and assigns UID 10001 ownership.
- Report redaction initially left `Bearer` credentials behind after replacing
  the authorization prefix; pattern order was corrected to remove bearer values
  first.

### Limitations

- Header-based local caller identity is not production-grade authentication.
- The host app port mapping was configured in Compose config but not observed
  as an active binding during this environment check.
- Application-only HTTP registration/execution routes were not network-integrated.
  T09 verifies app-to-MCP read access and existing T07 unit behavior.
- Ollama inference remains unverified; T10/T11 remain open.

## 2026-11-29 — T10 P0 Validation and T11 Demo Readiness

**Status:** T10 and T11 are `DONE` for the deterministic local fallback rehearsal.
Real Ollama inference remains blocked under T01. T12 or later work was not started.

### Validation evidence

- Pinned full test suite: **91 passed**, 2 non-failing deprecation warnings,
  exit 0.
- T09 executable validation:
  `python scripts/validate_t08_t09.py`
  Result: `T09_COMPOSE_VALIDATION=PASS`.
- Repeatable demo:
  `python scripts/smoke_demo.py`
  Result: `DEMO_PASS=PASS`.
- Smoke output verified five-tool MCP discovery, RAG retrieval, deterministic
  fallback labelling, synthetic fault activation, rejection without reset,
  explicit approval, successful fixed reset, persisted success status, and the
  bounded report shape.
- Demo operation `OP-DEMO-T10-001` remained `success` after container restart
  and its exact SHA-256 fingerprint remained unchanged.

### Known limitations

- T01 Ollama inference remains BLOCKED; no real-LLM success is claimed.
- Header-based local caller identity is MVP-only, not production-grade.
- Application-only HTTP remediation integration remains deferred.
- No AWS deployment was performed.
- Host app-port availability was not fully verified across the environment.
