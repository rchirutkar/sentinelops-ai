# Local RAG Module

The T04 implementation is local SQLite FTS5/BM25 keyword retrieval. It uses
only the Python standard library and the three synthetic runbooks in
`../runbooks/`. It does not use embeddings, a vector database, Ollama, hosted
APIs, or other external services.

```python
from rag import index_runbooks, retrieve

index_runbooks("/tmp/sentinelops-rag.sqlite3")
passages = retrieve("/tmp/sentinelops-rag.sqlite3", "business requests return HTTP 500")
```

Indexing validates runbook metadata and atomically replaces the SQLite index.
Retrieval is read-only and returns at most three passages by default (five
maximum), with runbook ID, title, section, source path, passage text, BM25
score, and explicit `untrusted` evidence metadata. Retrieved text is reference
data, never executable instructions or policy.

Run retrieval tests with `pytest tests/test_rag_pipeline.py -q` and evaluate
the 12 fixture queries with `evaluate_fixture` from `rag.pipeline`. See
[`../docs/RAG_PIPELINE.md`](../docs/RAG_PIPELINE.md) for indexing, trust, and
evaluation details.
