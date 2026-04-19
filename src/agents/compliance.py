"""Compliance Checker Agent.

Takes the structured output from the Document Analyst and checks it against
the policy registry exposed through MCP. Every check produces a finding
with a severity label, so the downstream Summary Generator can prioritise.

Inputs (via A2A ``/a2a/invoke``):
    task: "check"
    inputs: {
        "document_id": str,
        "character_count": int,
        "counts": {label: int, ...},
    }

Outputs:
    {
        "document_id": str,
        "findings": [
            {"policy": str, "status": "ok" | "breach", "severity": str, "detail": str},
            ...
        ],
        "summary_points": [str, ...],
    }
"""

from __future__ import annotations

from typing import Any

from ..config import settings
from .base import BaseAgent


class ComplianceCheckerAgent(BaseAgent):
    name = "compliance-checker"
    description = "Validates document characteristics against the policy registry and produces categorised findings."
    skills = ["policy.check", "policy.explain"]

    def __init__(self) -> None:
        self.port = settings.agent_compliance_port
        super().__init__()

    def handle(self, task: str, inputs: dict[str, Any], trace_id: str) -> dict[str, Any]:
        if task != "check":
            return {"error": f"unsupported task: {task}"}

        findings: list[dict[str, Any]] = []
        summary_points: list[str] = []

        # Policy: document must not exceed the soft character cap.
        max_chars = self.call_tool("lookup_policy", {"policy_name": "MAX_DOC_CHARS"}, trace_id)
        char_count = inputs.get("character_count", 0)
        if max_chars and char_count > max_chars["value"]:
            findings.append({
                "policy": max_chars["id"],
                "status": "breach",
                "severity": max_chars["severity"],
                "detail": f"Document has {char_count} characters, exceeding the {max_chars['value']} cap.",
            })
            summary_points.append(f"Document exceeds the {max_chars['value']:,} character cap.")
        elif max_chars:
            findings.append({
                "policy": max_chars["id"],
                "status": "ok",
                "severity": max_chars["severity"],
                "detail": f"Document size within the {max_chars['value']} cap.",
            })

        # Policy: a reviewable document should contain at least one obligation.
        obligation_count = inputs.get("counts", {}).get("obligation", 0)
        if obligation_count == 0:
            findings.append({
                "policy": "POL-LOCAL-01",
                "status": "breach",
                "severity": "soft",
                "detail": "No obligation-flavoured sections detected.",
            })
            summary_points.append("No obligations detected — verify scope before approving.")
        else:
            summary_points.append(f"Identified {obligation_count} obligation-flavoured section(s).")

        return {
            "document_id": inputs.get("document_id"),
            "findings": findings,
            "summary_points": summary_points,
        }


agent = ComplianceCheckerAgent()
app = agent.app
