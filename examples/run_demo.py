"""End-to-end demo.

Launches the MCP server, the three agents, and the orchestrator in-process
using uvicorn threads, then sends a sample document through the pipeline
and prints the result plus the last few audit-log entries.

Run from the repo root:

    python examples/run_demo.py
"""

from __future__ import annotations

import os
import sys
import threading
import time

# Ensure the repo root is on the path so ``src`` is importable.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import httpx
import uvicorn

from src.agents.analyst import app as analyst_app
from src.agents.compliance import app as compliance_app
from src.agents.summary import app as summary_app
from src.config import settings
from src.governance import read_all
from src.mcp_server import app as mcp_app
from src.orchestrator import app as orchestrator_app


def _serve(app, port: int) -> threading.Thread:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    return thread


SAMPLE_DOCUMENT = """\
Section 1 — Scope
This agreement shall govern the reviewing party's obligations regarding
the handling of the referenced material for a term of five years.

Section 2 — Obligations
The recipient must retain a complete copy of all related records, including
three supporting exhibits numbered 101, 102 and 103. Records shall be held
in a secure repository.

Section 3 — Permitted uses
The recipient may share the material with up to four named advisers,
provided each adviser is bound by an equivalent confidentiality obligation.

Section 4 — Effective date
This agreement becomes effective on 01 January 2026 and remains in force
until terminated in writing by either party.
"""


def wait_for_healthy(url: str, tries: int = 40) -> None:
    for _ in range(tries):
        try:
            if httpx.get(url, timeout=1.0).status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError(f"service at {url} never became healthy")


def main() -> None:
    # Make sure every run starts with a clean audit log.
    if settings.audit_log_path.exists():
        settings.audit_log_path.unlink()

    _serve(mcp_app, settings.mcp_server_port)
    _serve(analyst_app, settings.agent_analyst_port)
    _serve(compliance_app, settings.agent_compliance_port)
    _serve(summary_app, settings.agent_summary_port)
    _serve(orchestrator_app, settings.orchestrator_port)

    for port in [
        settings.mcp_server_port,
        settings.agent_analyst_port,
        settings.agent_compliance_port,
        settings.agent_summary_port,
        settings.orchestrator_port,
    ]:
        wait_for_healthy(f"http://127.0.0.1:{port}/healthz")

    print("All services healthy. Sending sample document to orchestrator...\n")

    resp = httpx.post(
        f"http://127.0.0.1:{settings.orchestrator_port}/review",
        json={"document_id": "SAMPLE-001", "content": SAMPLE_DOCUMENT},
        timeout=60.0,
    )
    resp.raise_for_status()
    result = resp.json()

    print("=" * 72)
    print("RESULT")
    print("=" * 72)
    print(f"Recommendation : {result['recommendation']}")
    print(f"Summary        : {result['summary']}")
    print(f"Trace id       : {result['trace_id']}")
    print(f"Findings       : {len(result['compliance']['findings'])}")

    print("\n" + "=" * 72)
    print("LAST 8 AUDIT-LOG EVENTS")
    print("=" * 72)
    for entry in read_all()[-8:]:
        print(f"  {entry['ts']}  {entry['event']}")


if __name__ == "__main__":
    main()
