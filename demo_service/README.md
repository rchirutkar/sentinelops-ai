# SentinelOps Demo Service

The FastAPI service uses synthetic state only. It exposes health/readiness, synthetic status/logs, one business endpoint, and internal fault controls limited to `http_500`, `high_latency`, and `configuration_drift`.

The only remediation route is `POST /internal/remediation/reset-fault`. It accepts exactly `target=sentinelops-demo` and `scope=all_demo_faults`; the stable operation ID is supplied in `Idempotency-Key`, and the incident ID is supplied in `X-Incident-ID` so the service can persist the approved request fingerprint. It does not accept commands, shell input, arbitrary targets, Docker operations, or additional body fields.

Operation state and synthetic fault state are stored in SQLite at `DEMO_DB_PATH` (default `/data/operations.sqlite3`). The standalone Compose definition mounts the database directory from the named `demo-operation-data` volume on the internal `mcp-demo` network and publishes no host port. The application and MCP services must not mount this database.

Operation creation commits an `in_progress` row first. The later transaction clears all synthetic fault state and records `success` together. Matching retries return the stored result; a reused operation ID with a different fingerprint is rejected. `GET /internal/operations/{operation_id}` returns only the bounded operation ID, status, and stored fingerprint.

Run focused tests in the pinned Python container with:

```sh
docker build --pull=false --file demo_service/Dockerfile --target test --tag sentinelops-demo-test:local .
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --user 10001:10001 sentinelops-demo-test:local python -m pytest -q -p no:cacheprovider /app/tests/test_demo_service.py
```

The internal remediation and fault-control routes are not published to the host. The service has no production connectivity, credentials, Docker socket, shell execution, or unrestricted filesystem access.
