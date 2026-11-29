# Scripts Documentation

## T11 repeatable demo

```bash
python scripts/smoke_demo.py
```

This starts the synthetic three-service Compose stack and demonstrates the
deterministic fallback label, MCP/RAG investigation, explicit rejection,
controlled approval/remediation, persisted operation status, and report output.
It uses no hosted provider or real credentials.

## T09 integration validation

```bash
python scripts/validate_t08_t09.py
```

Run this while the Compose stack is started. It verifies service health,
app/MCP and MCP/demo reachability, app/demo isolation, and MCP/demo ports. Documentation

Reserved for setup, smoke-test, fixture-generation, and demo scripts.

Scripts must not perform destructive operations or provision AWS resources.
