"""Base class for A2A-compliant agents.

Every concrete agent in this blueprint is a small FastAPI app that:

1. Publishes an **Agent Card** at ``/.well-known/agent.json`` declaring its
   capabilities — the A2A discovery contract.
2. Exposes a uniform ``/a2a/invoke`` endpoint so peers and the orchestrator
   can call it without caring about implementation details.
3. Calls tools through the MCP server rather than reaching into enterprise
   systems directly.
4. Records every step through the governance audit log.

Subclasses implement the ``handle`` method — everything else is inherited.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import FastAPI
from pydantic import BaseModel

from ..config import settings
from ..governance import record


class AgentCard(BaseModel):
    """Lightweight A2A agent card.

    The real A2A specification carries more fields (auth schemes, endpoints
    for each skill, signing info). This shape is enough for the blueprint
    to demonstrate the contract and is forward-compatible: extra fields are
    ignored by simple clients.
    """
    name: str
    description: str
    version: str = "1.0.0"
    skills: list[str]
    endpoint: str


class InvokeRequest(BaseModel):
    task: str
    inputs: dict[str, Any] = {}
    trace_id: str | None = None


class InvokeResponse(BaseModel):
    agent: str
    task: str
    trace_id: str
    outputs: dict[str, Any]


class BaseAgent:
    """Wraps a FastAPI app that implements the A2A agent contract."""

    name: str = "base-agent"
    description: str = "A reference agent"
    skills: list[str] = []
    port: int = 8000

    def __init__(self) -> None:
        self.app = FastAPI(title=self.name)
        self._register_routes()

    # --- subclass hook ---------------------------------------------------

    def handle(self, task: str, inputs: dict[str, Any], trace_id: str) -> dict[str, Any]:
        """Override in subclasses. Return a JSON-serialisable dict of outputs."""
        raise NotImplementedError

    # --- routes ----------------------------------------------------------

    def _register_routes(self) -> None:
        @self.app.get("/.well-known/agent.json", response_model=AgentCard)
        def agent_card() -> AgentCard:
            return AgentCard(
                name=self.name,
                description=self.description,
                skills=self.skills,
                endpoint=f"http://localhost:{self.port}/a2a/invoke",
            )

        @self.app.post("/a2a/invoke", response_model=InvokeResponse)
        def invoke(req: InvokeRequest) -> InvokeResponse:
            tid = record(
                "a2a.agent.invoke",
                trace_id=req.trace_id,
                agent=self.name,
                task=req.task,
                input_keys=list(req.inputs),
            )
            outputs = self.handle(req.task, req.inputs, tid)
            record(
                "a2a.agent.result",
                trace_id=tid,
                agent=self.name,
                task=req.task,
                output_keys=list(outputs),
            )
            return InvokeResponse(
                agent=self.name, task=req.task, trace_id=tid, outputs=outputs,
            )

        @self.app.get("/healthz")
        def healthz() -> dict[str, str]:
            return {"status": "ok", "agent": self.name}

    # --- helpers available to subclasses ---------------------------------

    def call_tool(self, tool: str, arguments: dict[str, Any], trace_id: str) -> dict[str, Any]:
        """Invoke an MCP tool and return the result payload."""
        url = f"http://localhost:{settings.mcp_server_port}/mcp/invoke"
        payload = {"tool": tool, "arguments": arguments, "trace_id": trace_id}
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json()["result"]

    def call_peer(self, peer_url: str, task: str, inputs: dict[str, Any], trace_id: str) -> dict[str, Any]:
        """Invoke another agent over A2A and return its outputs."""
        payload = {"task": task, "inputs": inputs, "trace_id": trace_id}
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(f"{peer_url}/a2a/invoke", json=payload)
            resp.raise_for_status()
            return resp.json()["outputs"]
