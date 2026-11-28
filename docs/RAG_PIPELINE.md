# RAG Pipeline

## Recommended MVP

Use a single low-complexity **SQLite FTS5/BM25 retrieval** implementation in the SentinelOps application. Runbooks remain Markdown files on disk. Ingestion extracts headings and text into SQLite, while the retrieval API returns matching chunks and source metadata. This requires no embedding model, no paid service, no separate vector container, and is a practical deterministic fallback.

If semantic matching is needed after the initial implementation, use an in-process embedding library and a local vector store (such as Chroma). This remains an optional enhancement; compatibility and model size must be validated in the disposable Python container.

## Practical Alternatives

| Option | Operational Complexity | Cost | Recommended Use |
|---|---|---:|---|
| SQLite FTS5/BM25 | Low; one library/store already available | $0 | Selected MVP fallback and initial retrieval |
| Chroma embedded + local embeddings | Medium; package/model compatibility and storage | $0 | Optional semantic retrieval if time permits |
| FAISS + local embeddings | Medium/high; manual index lifecycle and metadata | $0 | Deferred; unnecessary for the small capstone corpus |
| External vector database or hosted embeddings | High; network, credentials, quota | Potentially paid | Out of scope |

## Ingestion

1. Read Markdown runbooks and synthetic incident documents.
2. Normalize headings and strip secrets.
3. Chunk by heading and paragraph into approximately 300-600 tokens per chunk. Preserve section context and overlap adjacent chunks only when fixture retrieval tests demonstrate a benefit.
4. Attach document ID, title, section, source path, and revision.
5. Index text in SQLite FTS5 and optionally persist embeddings for a future semantic index.
6. Fail safely if a runbook is unreadable or missing; do not search outside the approved runbook directory.

## Retrieval

- Retrieve top 5 chunks with metadata filtering.
- Deduplicate overlapping chunks.
- Re-rank locally if practical.
- Limit context to the approved runbook set.
- Require cited source IDs and heading/document metadata in the generated result.
- Return a deterministic `NO_RUNBOOK_FOUND` result if no indexed or thresholded match is available.

## Embedding and Fallback Strategy

- Default embedding strategy: none; FTS5/BM25 lexical retrieval is the deterministic implementation.
- Optional embeddings: use a pinned local model only after Python/package compatibility and memory/size checks pass.
- If embeddings or the local model are unavailable, continue with lexical retrieval and deterministic incident/report output.
- Never allow a cloud embedding or LLM API to become mandatory.
- LLM deterministic fallback does not replace failed RAG retrieval. If indexing or retrieval fails, report the retrieval error or `NO_RUNBOOK_FOUND` as appropriate; do not fabricate a citation or imply that a runbook was retrieved.
- Every citation must resolve to an indexed document ID and section. The application validates citation references against retrieved source metadata before including them in the final report.

## Evaluation

Create 10-15 question/query fixtures mapped to known runbook chunks. The corpus must cover the three mandatory incident types:

- HTTP 500 responses.
- High latency.
- Configuration drift.

Include multiple wording variations for each incident type, such as symptom-first, component-specific, and paraphrased queries. Fixtures must not be limited to exact phrases copied from runbook headings or section titles.

- Recall@3 target >= 80%.
- Top-1 relevant target >= 70%.
- Mean retrieval latency target <= 1 second local.
- Zero retrievals from unapproved or production paths.

These targets are MVP estimates and must be recorded as measured, not assumed.
