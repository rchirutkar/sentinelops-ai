# SentinelOps Demo Service

Reserved for the dedicated FastAPI demo service documentation.

The future service will expose synthetic health, readiness, business, and bounded fault endpoints. It will not access production infrastructure.

It will also expose a bounded internal remediation endpoint for `reset_demo_fault`. The endpoint accepts no arbitrary command or shell input and is limited to resetting synthetic demo faults. It must not expose container or Docker control.
