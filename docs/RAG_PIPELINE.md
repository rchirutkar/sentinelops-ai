# RAG Pipeline

## T04 MVP

The local MVP indexes only the three synthetic Markdown runbooks in `runbooks/`.
It uses Python's standard-library `sqlite3` and SQLite FTS5 with BM25 ranking.
It does not use a vector database, embedding model, hosted API, Ollama, or
external service. Retrieval is keyword-based and is not semantic retrieval.
The selected T04 baseline uses the built-in `unicode61` tokenizer.

## Practical Alternatives

| Option | Operational Complexity | Cost | Recommended Use |
|---|---|---:|---|
| SQLite FTS5/BM25 | Low; one library/store already available | $0 | Selected T04 implementation |
| Chroma embedded + local embeddings | Medium; package/model compatibility and storage | $0 | Not part of T04; requires separate approval |
| FAISS + local embeddings | Medium/high; manual index lifecycle and metadata | $0 | Not part of T04; requires separate approval |
| External vector database or hosted embeddings | High; network, credentials, quota | Potentially paid | Out of scope |

## Ingestion

1. Read only direct Markdown children of the configured runbook directory.
2. Validate frontmatter document ID, title, revision, synthetic marker, and untrusted-content marker.
3. Split by Markdown section and paragraph, keeping the section heading as passage metadata; split oversized text at word boundaries.
4. Cap passages at 1,200 characters and record document ID, title, section, source path, and revision.
5. Replace the runbook and passage tables and FTS5 index in one SQLite transaction. Read and validate all sources before opening the transaction so invalid input cannot erase the prior index. Re-indexing upgrades the prior FTS schema transactionally.
6. Reject symlinked runbooks and fail explicitly if sources are missing or unreadable.

## Retrieval

- `rag.pipeline.retrieve(database_path, query, limit=3)` returns up to three passages by default, with a hard maximum of five.
- Queries are tokenized into quoted FTS5 terms and bound as a SQL parameter. Raw user text is never interpolated into SQL or FTS5 syntax.
- Passage size, query length (1,000 characters), and result count are bounded. Empty and unmatched queries return an empty list; malformed types and overlong queries raise clear errors.
- The FTS5 table indexes passage text only with `unicode61`. Runbook
  title and section remain relational metadata used in returned results, not
  ranking fields.
- BM25 determines ordering over passage text. Each result includes runbook ID, title, section, relative source path, passage text, and score.
- The database is opened in read-only mode for retrieval. The retrieval module does not call tools, network services, or remediation.

## Trust boundary

Each result marks its content as `untrusted` and as
`retrieved_runbook_evidence`, with a handling note that it is reference data,
not policy. Prompt-like text remains literal passage content. It must not
change system instructions, tool permissions, approval rules, or execution
policy. The RAG module has no MCP or demo-service execution dependency.

## Evaluation

`fixtures/retrieval_queries.json` contains 12 synthetic queries mapped to an
expected runbook ID and section across the three incident types:

- HTTP 500 responses.
- High latency.
- Configuration drift.

Evaluation treats a passage as relevant when its runbook ID matches the
fixture's expected runbook ID. The report measures Precision@3 (relevant
passages divided by three, averaged across queries), Recall@3 (queries with an
expected runbook in the first three), MRR (first relevant rank), top-1
relevance, and mean query latency. Measured values and exact test evidence are
recorded in `DEVELOPMENT_LOG.md`. The selected passage-text-only `unicode61`
baseline returns Precision@3 0.5833, Recall@3 1.0000, MRR 0.8194, and top-1
relevance of 8/12 (66.7%), below the 70% target. The title/section weighting
and Porter-tokenization experiments were reverted; all experiment results and
the baseline comparison are in `DEVELOPMENT_LOG.md`.

The three-document corpus and 12 authored synthetic queries are small and
domain-specific. They do not establish generalization, semantic understanding,
production quality, or statistical confidence. BM25 depends on lexical overlap
and may miss paraphrases or rank repeated terms unexpectedly.
