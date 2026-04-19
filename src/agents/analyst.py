"""Document Analyst Agent.

Specialises in pulling structure out of an incoming document: sections,
candidate facts, a rough taxonomy of what each section is. It consumes the
``parse_document`` and ``classify_content`` MCP tools.

Inputs (via A2A ``/a2a/invoke``):
    task: "analyse"
    inputs: {"document_id": str, "content": str}

Outputs:
    {
        "document_id": str,
        "section_count": int,
        "sections": [str, ...],
        "labels": [str, ...],
        "counts": {label: int, ...},
        "candidate_facts": [str, ...],
    }
"""

from __future__ import annotations

from typing import Any

from ..config import settings
from .base import BaseAgent


class DocumentAnalystAgent(BaseAgent):
    name = "document-analyst"
    description = "Extracts structured sections, candidate facts, and a section-level taxonomy from a document."
    skills = ["document.parse", "document.classify"]

    def __init__(self) -> None:
        self.port = settings.agent_analyst_port
        super().__init__()

    def handle(self, task: str, inputs: dict[str, Any], trace_id: str) -> dict[str, Any]:
        if task != "analyse":
            return {"error": f"unsupported task: {task}"}

        parsed = self.call_tool(
            "parse_document",
            {"document_id": inputs["document_id"], "content": inputs["content"]},
            trace_id,
        )
        classified = self.call_tool(
            "classify_content",
            {"sections": parsed["sections"]},
            trace_id,
        )

        return {
            "document_id": parsed["document_id"],
            "section_count": parsed["section_count"],
            "sections": parsed["sections"],
            "labels": classified["labels"],
            "counts": classified["counts"],
            "candidate_facts": parsed["candidate_facts"],
            "character_count": parsed["character_count"],
        }


agent = DocumentAnalystAgent()
app = agent.app
