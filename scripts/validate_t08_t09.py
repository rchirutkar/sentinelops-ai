from __future__ import annotations

import json
import subprocess
import time


def run(args: list[str]) -> str:
    return subprocess.run(
        args,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    ).stdout


def main() -> None:
    config = json.loads(
        subprocess.run(
            ["docker", "compose", "config", "--format", "json"],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
        ).stdout
    )
    services = config["services"]
    assert set(services) == {
        "sentinelops-app",
        "sentinelops-mcp",
        "sentinelops-demo",
    }
    assert "ports" not in services["sentinelops-mcp"]
    assert "ports" not in services["sentinelops-demo"]

    for container in (
        "sentinelops-ai-sentinelops-app-1",
        "sentinelops-ai-sentinelops-mcp-1",
        "sentinelops-ai-sentinelops-demo-1",
    ):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            result = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.Health.Status}}", container],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if result.returncode == 0 and result.stdout.strip() == "healthy":
                break
            time.sleep(2)
        else:
            raise RuntimeError(container + " did not become healthy")

    app_probe = run(
        [
            "docker",
            "exec",
            "sentinelops-ai-sentinelops-app-1",
            "python",
            "-c",
            "import socket; s=socket.socket(); s.settimeout(2); "
            "r=s.connect_ex(('sentinelops-mcp',8000)); s.close(); "
            "print(r)",
        ]
    )
    if app_probe.strip() != "0":
        raise RuntimeError("app-to-mcp health probe failed")

    direct_app_demo = subprocess.run(
        [
            "docker",
            "exec",
            "sentinelops-ai-sentinelops-app-1",
            "python",
            "-c",
            "import socket\n"
            "try:\n socket.gethostbyname('sentinelops-demo'); raise SystemExit(1)\n"
            "except socket.gaierror:\n raise SystemExit(0)",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert direct_app_demo.returncode == 0

    mcp_probe = run(
        [
            "docker",
            "exec",
            "sentinelops-ai-sentinelops-mcp-1",
            "python",
            "-c",
            "import urllib.request; print(urllib.request.urlopen('http://sentinelops-demo:8000/health',timeout=3).read().decode())",
        ]
    )
    assert '"status":"ok"' in mcp_probe
    print("T09_COMPOSE_VALIDATION=PASS")


if __name__ == "__main__":
    main()
