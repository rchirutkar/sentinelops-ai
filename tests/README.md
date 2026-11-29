# Tests Documentation

Reserved for unit, integration, end-to-end, security-negative, and retrieval-evaluation tests.

Mandatory validation must cover approval bypass, MCP allow-list enforcement, remediation verification, and report/audit completeness.

T05 adds focused MCP tests in `test_mcp_server.py` for protocol
initialization/discovery, successful read-only invocation, unknown-tool
rejection, closed schemas, role visibility, redaction, output bounds,
timeouts, audit writes, caller authorization, and absence of remediation and
approval operations.
