"""Summary Generator Agent.

Takes the analyst's structure and the compliance findings and produces a
short, human-readable recommendation. In production this is where a
house-style LLM prompt and a length budget would live — the stub here
simply composes a deterministic summary through the MCP summarisation tool.

Inputs (via A2A ``/a2a/invoke``):
    task: "summarise"
    inputs: {
        "document_id": str,
        "analyst_output": {...},
        "compliance_output": {...},
    }

Outputs:
    {
        "document_id": str,
        "recommendation": str,
        "summary": str,
        "bullet_count": int,
    }
"""

from __future__ import annotations

from typing import Any

from ..config import settings
from .base import BaseAgent


def _derive_recommendation(findings: list[dict[str, Any]]) -> str:
    if any(f["status"] == "breach" and f["severity"] == "mandatory" for f in findings):
        return "REJECT — mandatory policy breach detected"
    if any(f["status"] == "breach" for f in findings):
        return "REVIEW — soft policy breach, human decision required"
    return "APPROVE — no policy breaches detected"


class SummaryGeneratorAgent(BaseAgent):
    name = "summary-generator"
    description = "Produces a final recommendation and summary from analyst and compliance outputs."
    skills = ["summary.generate", "recommendation.derive"]

    def __init__(self) -> None:
        self.port = settings.agent_summary_port
        super().__init__()

    def handle(self, task: str, inputs: dict[str, Any], trace_id: str) -> dict[str, Any]:
        if task != "summarise":
            return {"error": f"unsupported task: {task}"}

        analyst = inputs.get("analyst_output", {})
        compliance = inputs.get("compliance_output", {})

        points: list[str] = []
        points.append(
            f"Document contains {analyst.get('section_count', 0)} section(s) "
            f"and {analyst.get('character_count', 0)} characters."
        )
        points.extend(compliance.get("summary_points", []))

        result = self.call_tool(
            "summarize_findings",
            {"points": points, "style": "executive"},
            trace_id,
        )

        return {
            "document_id": inputs.get("document_id"),
            "recommendation": _derive_recommendation(compliance.get("findings", [])),
            "summary": result["summary"],
            "bullet_count": result["bullet_count"],
        }


agent = SummaryGeneratorAgent()
app = agent.app
