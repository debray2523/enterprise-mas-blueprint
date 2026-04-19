"""Smoke tests that exercise the tool layer and agent logic in-process.

These are intentionally simple and do not start the HTTP services — they
import the tool functions and the agent ``handle`` methods directly.
Run with ``pytest`` from the repo root.
"""

from __future__ import annotations

import sys
from pathlib import Path


# Put the repo root on sys.path so ``src`` imports cleanly under pytest.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.mcp_server.tools import TOOLS, parse_document, tool_manifest  # noqa: E402


def test_tool_manifest_has_entries() -> None:
    manifest = tool_manifest()
    names = {t["name"] for t in manifest}
    assert {"parse_document", "lookup_policy", "classify_content", "summarize_findings"} <= names


def test_parse_document_returns_sections() -> None:
    content = "Intro paragraph.\n\nSecond paragraph with 42 as a fact."
    result = parse_document(document_id="T1", content=content)
    assert result["section_count"] == 2
    assert any("42" in fact for fact in result["candidate_facts"])


def test_all_tools_are_callable() -> None:
    for name, func in TOOLS.items():
        assert callable(func), f"tool {name} is not callable"
