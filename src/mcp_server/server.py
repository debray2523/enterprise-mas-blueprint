"""An MCP-shaped tool server.

This is not the full Model Context Protocol specification — the blueprint
keeps things intentionally simple. What it *is* is the same shape: a
discoverable manifest of tools, a uniform invocation endpoint, structured
JSON in and out, and an audit record per call.

Endpoints
---------
* ``GET  /mcp/manifest`` — list of available tools and their descriptions
* ``POST /mcp/invoke``   — call a tool by name with JSON arguments

In a production deployment you would either (a) wrap an existing MCP server
implementation, or (b) stand this up behind an authenticating gateway.
Either way the *contract* — JSON tool calls through a single entry point —
is what lets agents stay decoupled from the tools they use.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ..governance import record
from .tools import TOOLS, tool_manifest


app = FastAPI(title="Enterprise MAS Blueprint — MCP Server", version="1.0.0")


class InvokeRequest(BaseModel):
    tool: str
    arguments: dict[str, Any] = {}
    trace_id: str | None = None


class InvokeResponse(BaseModel):
    tool: str
    trace_id: str
    result: dict[str, Any]


@app.get("/mcp/manifest")
def manifest() -> dict[str, Any]:
    """Return the list of tools available on this server."""
    return {"tools": tool_manifest()}


@app.post("/mcp/invoke", response_model=InvokeResponse)
def invoke(req: InvokeRequest) -> InvokeResponse:
    """Dispatch a call to the named tool and audit-log the invocation."""
    if req.tool not in TOOLS:
        raise HTTPException(status_code=404, detail=f"unknown tool: {req.tool}")

    tid = record(
        "mcp.tool.invoke",
        trace_id=req.trace_id,
        tool=req.tool,
        arguments=req.arguments,
    )

    try:
        result = TOOLS[req.tool](**req.arguments)
    except TypeError as exc:
        record("mcp.tool.error", trace_id=tid, tool=req.tool, error=str(exc))
        raise HTTPException(status_code=400, detail=f"bad arguments: {exc}") from exc

    record("mcp.tool.result", trace_id=tid, tool=req.tool, result_keys=list(result))
    return InvokeResponse(tool=req.tool, trace_id=tid, result=result)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
