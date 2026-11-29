# Improvements Backlog

This backlog tracks deferred improvements separately from mandatory capstone
tasks. Entries are not authorized for implementation by being listed here;
each requires review and approval before work begins.

## Accepted T04 limitation

The selected T04 baseline uses passage-text-only SQLite FTS5/BM25 with the
`unicode61` tokenizer. Its fixed 12-query evaluation returned Precision@3
**0.5833**, Recall@3 **12/12**, MRR **0.8194**, and top-1 relevance **8/12
(66.7%)**, below the 70% top-1 target. This limitation is accepted for the
capstone. Improving top-1 relevance remains a deferred improvement, not a
mandatory capstone task.

## Candidates

| Improvement | Priority | Reason | Expected benefit | Dependencies | Status |
|---|---|---|---|---|---|
| Improve RAG top-1 relevance beyond 70% | Medium | The accepted baseline reaches 66.7% top-1 on the small fixed evaluation set. | More expected runbooks ranked first while retaining safe, cited retrieval. | Approved retrieval experiment; unchanged baseline queries and labels for comparison; fresh-index evaluation and regression checks. | Deferred; not required for capstone acceptance. |
| Evaluate larger local LLM models | High | Local-model capability and bounded inference were not established in T01. | Better investigation and reporting quality while retaining an explicitly configured local provider. | Approved model/runtime evaluation; compatible hardware and pinned dependencies; synthetic-only bounded evaluation. No model downloads without approval. | Deferred; T01 inference remains blocked. |
| Add semantic/vector retrieval | Medium | Current keyword-based BM25 may miss paraphrases or low-overlap queries. | Potentially improve retrieval for semantically similar wording. | Approved architecture change; local embedding/runtime decision; expanded relevance evaluation and security/resource review. | Deferred; not part of T04. |
| Expand retrieval evaluation dataset | Medium | Twelve synthetic queries are too small and domain-specific to establish generalization. | More reliable comparative measurements and broader coverage of phrasing and edge cases. | Additional synthetic queries; human-reviewed expected runbook labels; keep the existing 12-query baseline unchanged for comparisons. | Deferred. |
| Evaluate production-grade authentication | Medium | The capstone's local operator authentication is not a production identity design. | Stronger identity assurance, lifecycle management, and operational controls. | Requirements and threat-model review; approved identity approach; authorization and approval-flow tests. | Deferred; capstone authentication scope is unchanged. |
| Add AWS sandbox deployment | Low | The current capstone does not validate cloud deployment or AWS operations. | Evaluate deployment, networking, and operations in a bounded cloud environment. | Explicit AWS/Terraform approval; cost, identity, network, and teardown plans; isolated sandbox credentials. | Deferred; no resources provisioned. |

## Scope rule

Do not implement backlog items during the mandatory capstone scope unless a
necessary change is identified, reviewed, and explicitly approved. Listing an
item here does not authorize application changes, dependency installation,
model downloads, cloud provisioning, or infrastructure initialization.
