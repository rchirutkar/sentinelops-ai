# Cost Estimation

## Baseline

The baseline is zero incremental infrastructure cost: Docker runs locally and all models, embeddings, runbooks, logs, and storage use local resources.

| Resource | Baseline Cost | Requirement |
|---|---|---|
| Local compute | Existing workstation | Docker and optional model runtime |
| Model downloads | Free but bandwidth/storage dependent | Licensing review required |
| Embeddings/vector store | Free/local | RAM/disk capacity |
| GitHub | Existing free tier if applicable | Repository and PR workflow |
| AWS | $0 in capstone; no resources | AWS deferred |
| Paid LLM API | $0 mandatory | Hosted provider is explicitly opt-in, not a fallback |
| Ollama/model download | $0; bandwidth/storage and licensing vary | Hardware/model validation required |

## Risks

- A large local model may exceed available memory or time.
- External model fallback may introduce quota, privacy, and recurring cost.
- AWS Terraform and future deployment remain unpriced until architecture approval.

## Fallback

- Use the explicitly configured small local model for development and testing.
- If the selected LLM provider is unavailable, use the deterministic fallback and clearly label the result as `DETERMINISTIC_FALLBACK`.
- Never silently switch between local and hosted providers.
- A hosted provider must be explicitly configured and must document its quota, privacy, and recurring-cost implications.
- Future production deployments may use a larger model after hardware, latency, quality, licensing, and operating-cost evaluation.
