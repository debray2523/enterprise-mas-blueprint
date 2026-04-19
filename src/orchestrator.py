"""Orchestration layer.

The orchestrator is deliberately *not* an agent. Its job is to:

1. Accept an incoming request
2. Decide which agents to invoke and in what order (planning)
3. Apply policy checkpoints between steps (governance)
4. Keep shared state between agent invocations (state management)
5. Return a coherent response and a trace id that links every downstream
   event in the audit log (observability)

In this blueprint the plan is fixed — analyst → compliance → summary — but
extending it to conditional or looping plans is a change to this one file.
Every production orchestrator I have seen follows this shape; what changes
is how the plan is produced (static, LLM-authored, or compiled from a DSL).
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from .config import settings
from .governance import record


app = FastAPI(title="Enterprise MAS Blueprint — Orchestrator", version="1.0.0")


class ReviewRequest(BaseModel):
    document_id: str
    content: str


class ReviewResponse(BaseModel):
    trace_id: str
    document_id: str
    recommendation: str
    summary: str
    analyst: dict[str, Any]
    compliance: dict[str, Any]


def _policy_checkpoint(name: str, inputs: dict[str, Any], trace_id: str) -> None:
    """Record a policy checkpoint. Production versions would evaluate rules."""
    record("orchestrator.policy.checkpoint", trace_id=trace_id, checkpoint=name, inputs_seen=list(inputs))


def run_review(request: ReviewRequest) -> ReviewResponse:
    """Run the full three-agent plan for a document review."""
    import httpx  # local import keeps cold-start light

    tid = record(
        "orchestrator.plan.begin",
        document_id=request.document_id,
        plan=["analyst", "compliance", "summary"],
    )

    analyst_url = f"http://localhost:{settings.agent_analyst_port}"
    compliance_url = f"http://localhost:{settings.agent_compliance_port}"
    summary_url = f"http://localhost:{settings.agent_summary_port}"

    with httpx.Client(timeout=60.0) as client:
        # 1. Analyst
        _policy_checkpoint("pre-analysis", {"document_id": request.document_id}, tid)
        a_resp = client.post(
            f"{analyst_url}/a2a/invoke",
            json={"task": "analyse", "inputs": request.model_dump(), "trace_id": tid},
        )
        a_resp.raise_for_status()
        analyst_out = a_resp.json()["outputs"]

        # 2. Compliance
        _policy_checkpoint("pre-compliance", analyst_out, tid)
        c_resp = client.post(
            f"{compliance_url}/a2a/invoke",
            json={
                "task": "check",
                "inputs": {
                    "document_id": analyst_out["document_id"],
                    "character_count": analyst_out["character_count"],
                    "counts": analyst_out["counts"],
                },
                "trace_id": tid,
            },
        )
        c_resp.raise_for_status()
        compliance_out = c_resp.json()["outputs"]

        # 3. Summary
        _policy_checkpoint("pre-summary", compliance_out, tid)
        s_resp = client.post(
            f"{summary_url}/a2a/invoke",
            json={
                "task": "summarise",
                "inputs": {
                    "document_id": request.document_id,
                    "analyst_output": analyst_out,
                    "compliance_output": compliance_out,
                },
                "trace_id": tid,
            },
        )
        s_resp.raise_for_status()
        summary_out = s_resp.json()["outputs"]

    record("orchestrator.plan.complete", trace_id=tid, document_id=request.document_id)

    return ReviewResponse(
        trace_id=tid,
        document_id=request.document_id,
        recommendation=summary_out["recommendation"],
        summary=summary_out["summary"],
        analyst=analyst_out,
        compliance=compliance_out,
    )


@app.post("/review", response_model=ReviewResponse)
def review(req: ReviewRequest) -> ReviewResponse:
    return run_review(req)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "role": "orchestrator"}
