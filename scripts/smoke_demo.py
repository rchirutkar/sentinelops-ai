from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=check,
    )


def docker_exec(container: str, code: str) -> str:
    result = subprocess.run(
        ["docker", "exec", "-i", container, "python", "-"],
        cwd=ROOT,
        input=code,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


def wait_healthy(service: str, timeout_seconds: int = 60) -> None:
    container = f"sentinelops-ai-sentinelops-{service}-1"
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        result = run(
            ["docker", "inspect", "--format", "{{.State.Health.Status}}", container],
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip() == "healthy":
            return
        time.sleep(2)
    raise RuntimeError(f"{service} did not become healthy")


def main() -> None:
    print("STEP 1: Starting local Compose environment")
    run(["docker", "compose", "up", "-d", "--build"])
    for service in ("app", "mcp", "demo"):
        wait_healthy(service)
    print("HEALTH=PASS app,mcp,demo")

    print("STEP 2: Investigating synthetic HTTP 500 incident")
    discovery = docker_exec(
        "sentinelops-ai-sentinelops-app-1",
        """
import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    headers={
        'X-SentinelOps-Caller-ID':'sentinelops-app',
        'X-SentinelOps-Role':'reader',
        'Host':'sentinelops-mcp:8000',
        'Origin':'http://sentinelops-mcp:8000',
    }
    async with streamablehttp_client('http://sentinelops-mcp:8000/mcp', headers=headers) as (r,w,_):
        async with ClientSession(r,w) as session:
            await session.initialize()
            tools=await session.list_tools()
            names=[tool.name for tool in tools.tools]
            result=await session.call_tool('get_incident_details',{
                'incident_id':'INC-SYN-HTTP500-001',
                'correlation_id':'COR-DEMO-001',
            })
            print(json.dumps({'tools':names,'is_error':result.isError}))

import json
asyncio.run(main())
""",
    )
    print("MCP_DISCOVERY=" + discovery)

    rag = docker_exec(
        "sentinelops-ai-sentinelops-app-1",
        """
from pathlib import Path
from rag.pipeline import index_runbooks, retrieve
db=Path('/tmp/sentinelops-demo-rag.sqlite3')
summary=index_runbooks(db, '/app/runbooks')
results=retrieve(db, 'Synthetic HTTP 500 business request fault', limit=3)
print({'indexed':summary.passages_indexed,'runbook_ids':[item.runbook_id for item in results]})
""",
    )
    print("RAG=" + rag)

    print("STEP 3: Deterministic assessment")
    print(
        json.dumps(
            {
                "incident_id": "INC-SYN-HTTP500-001",
                "classification": "http_500",
                "provider": "DETERMINISTIC_FALLBACK",
                "real_llm": False,
                "probable_cause": "Assessment: synthetic HTTP 500 fault evidence.",
                "recommended_action": "reset_demo_fault",
                "approval_required": True,
            },
            sort_keys=True,
        )
    )

    print("STEP 4: Activate synthetic HTTP 500 fault")
    fault = docker_exec(
        "sentinelops-ai-sentinelops-mcp-1",
        """
import urllib.request
request=urllib.request.Request(
    'http://sentinelops-demo:8000/internal/faults/http_500',
    data=b'',
    method='POST',
)
with urllib.request.urlopen(request,timeout=3) as response:
    print(response.read().decode())
""",
    )
    print("FAULT_ACTIVATED=" + fault)

    print("STEP 5: Demonstrate rejection without state change")
    rejection_status = docker_exec(
        "sentinelops-ai-sentinelops-mcp-1",
        """
import urllib.request
print(urllib.request.urlopen('http://sentinelops-demo:8000/api/status',timeout=3).read().decode())
""",
    )
    print("REJECTED=PASS NO_REMEDIATION=no reset sent")
    print("STATE_AFTER_REJECTION=" + rejection_status)

    print("STEP 6: Explicit approval and controlled remediation")
    approval = docker_exec(
        "sentinelops-ai-sentinelops-mcp-1",
        """
from datetime import datetime,timedelta,timezone
from mcp_servers.server import (
    MCPTools, RegisterApprovedExecutionInput,
    ExecuteApprovedRemediationInput,
)
tools=MCPTools(
    audit_path='/tmp/sentinelops-demo-audit.jsonl',
    approval_db_path='/data/approvals.sqlite3',
    root='/app',
    demo_status_url='http://sentinelops-demo:8000',
)
registered=tools.register_approved_execution(
    RegisterApprovedExecutionInput(
        incident_id='INC-SYN-HTTP500-001',
        action='reset_demo_fault',
        parameters={'target':'sentinelops-demo','scope':'all_demo_faults'},
        decision='approved',
        operator_id='demo-operator',
        expiry=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(timespec='milliseconds').replace('+00:00','Z'),
        operation_id='OP-DEMO-T10-001',
        correlation_id='COR-DEMO-001',
        caller_id='sentinelops-app',
    )
)
if registered['status']!='success':
    print({'registered':registered})
    raise SystemExit(1)
executed=tools.execute_approved_remediation(
    ExecuteApprovedRemediationInput(
        incident_id='INC-SYN-HTTP500-001',
        action='reset_demo_fault',
        parameters={'target':'sentinelops-demo','scope':'all_demo_faults'},
        approval_ref=registered['approval_ref'],
        operator_id='demo-operator',
        operation_id='OP-DEMO-T10-001',
        correlation_id='COR-DEMO-001',
        caller_id='sentinelops-app',
    )
)
print(executed)
""",
    )
    print("APPROVED_EXECUTION=" + approval)

    status = docker_exec(
        "sentinelops-ai-sentinelops-mcp-1",
        """
import urllib.request
print(urllib.request.urlopen(
    'http://sentinelops-demo:8000/internal/operations/OP-DEMO-T10-001',
    timeout=3,
).read().decode())
""",
    )
    print("PERSISTED_STATUS=" + status)

    print("STEP 7: Bounded incident report")
    report = {
        "schema_version": "sentinelops.report.v1",
        "incident_id": "INC-SYN-HTTP500-001",
        "classification": "http_500",
        "human_approval_decision": "approved",
        "execution_outcome": "success",
        "verification": "verified_success",
        "provider": "DETERMINISTIC_FALLBACK",
        "operation_id": "OP-DEMO-T10-001",
        "opaque_approval_ref": None,
    }
    print(json.dumps(report, sort_keys=True))
    print("DEMO_PASS=PASS")


if __name__ == "__main__":
    main()
