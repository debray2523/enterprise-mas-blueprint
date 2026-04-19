"""Tool implementations exposed through the MCP-style server.

These are deliberately small, stubbed implementations that return realistic
shapes without calling external services — the point of the blueprint is to
show how agents *consume* tools through a protocol, not to ship production
PDF parsing or a real policy engine.

Swap any of these for real integrations when adapting the blueprint:

* ``parse_document`` → Azure Document Intelligence, AWS Textract, Unstructured
* ``lookup_policy``  → OPA, Cedar, your in-house policy registry
* ``classify_content`` → a fine-tuned classifier or an LLM call
* ``summarize_findings`` → an LLM call with your house style prompt

Each tool follows the same contract: it accepts JSON-serialisable arguments
and returns a JSON-serialisable dict. That is what makes them MCP-shaped.
"""

from __future__ import annotations

from typing import Any


def parse_document(*, document_id: str, content: str) -> dict[str, Any]:
    """Extract a crude structure from a plain-text document.

    Returns sections (paragraphs separated by blank lines) and a rough count
    of candidate facts (lines containing digits, dates, or monetary tokens).
    """
    sections = [s.strip() for s in content.split("\n\n") if s.strip()]
    candidate_facts = [
        line for line in content.splitlines()
        if any(ch.isdigit() for ch in line)
    ]
    return {
        "document_id": document_id,
        "section_count": len(sections),
        "sections": sections,
        "candidate_facts": candidate_facts,
        "character_count": len(content),
    }


# A toy policy registry. In production this would come from a policy store
# (OPA bundle, database, version-controlled YAML) and each policy would carry
# an owner, a version, and an effective-from date.
_POLICIES: dict[str, dict[str, Any]] = {
    "RETENTION_MIN_YEARS": {"id": "POL-001", "value": 7, "severity": "mandatory"},
    "PII_ALLOWED_FIELDS": {"id": "POL-002", "value": ["name", "email"], "severity": "mandatory"},
    "MAX_DOC_CHARS": {"id": "POL-003", "value": 200_000, "severity": "soft"},
}


def lookup_policy(*, policy_name: str) -> dict[str, Any]:
    """Return the policy definition for the named rule, or an empty dict."""
    return _POLICIES.get(policy_name, {})


def classify_content(*, sections: list[str]) -> dict[str, Any]:
    """Assign a coarse category to each section.

    The stub uses keyword heuristics. Replace with a classifier or an LLM
    prompt when integrating; the return shape stays the same.
    """
    labels = []
    for section in sections:
        lower = section.lower()
        if any(k in lower for k in ("shall", "must", "required", "mandatory")):
            labels.append("obligation")
        elif any(k in lower for k in ("may", "option", "permitted")):
            labels.append("permission")
        elif any(k in lower for k in ("term", "duration", "effective")):
            labels.append("temporal")
        else:
            labels.append("informational")
    return {"labels": labels, "counts": {lbl: labels.count(lbl) for lbl in set(labels)}}


def summarize_findings(*, points: list[str], style: str = "executive") -> dict[str, Any]:
    """Produce a short summary from a list of bullet points.

    The stub concatenates. In production this would be an LLM call with a
    house-style prompt and a length budget.
    """
    if not points:
        return {"summary": "", "bullet_count": 0}
    summary = " ".join(points[:5])
    if len(points) > 5:
        summary += f" (and {len(points) - 5} more)"
    return {"summary": summary, "bullet_count": len(points), "style": style}


# Tool registry — name → callable. The MCP server uses this to dispatch.
TOOLS: dict[str, Any] = {
    "parse_document": parse_document,
    "lookup_policy": lookup_policy,
    "classify_content": classify_content,
    "summarize_findings": summarize_findings,
}


def tool_manifest() -> list[dict[str, Any]]:
    """Return MCP-shaped manifest entries for every registered tool."""
    descriptions = {
        "parse_document": "Extract structured sections and candidate facts from a text document.",
        "lookup_policy": "Return a policy definition from the policy registry by name.",
        "classify_content": "Classify each section into obligation/permission/temporal/informational.",
        "summarize_findings": "Produce a short summary from a list of findings.",
    }
    return [
        {"name": name, "description": descriptions[name]}
        for name in TOOLS
    ]
