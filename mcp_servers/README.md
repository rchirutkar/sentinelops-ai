# MCP Servers Documentation

Reserved for MCP server setup and tool contracts.

Implementations must use typed schemas, explicit allow-lists, policy checks, bounded operations, and audit wrappers.

The separate MCP container uses Streamable HTTP on the internal Docker Compose network and is not publicly exposed. It communicates only with the orchestrator app and demo service. It has no Docker socket or Docker daemon capability.
