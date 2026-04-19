"""Central configuration for the enterprise MAS blueprint.

All tunables live here so the rest of the code stays free of magic values.
Environment variables override the defaults, so local development and
containerised deployment both work without editing source.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    # --- LLM backend -----------------------------------------------------
    # The blueprint is deliberately LLM-agnostic. Set LLM_BACKEND to one of:
    #   - "anthropic"  : uses the Anthropic Python SDK
    #   - "openai"     : uses the OpenAI Python SDK (works with Azure OpenAI too)
    #   - "mock"       : deterministic canned responses, no network calls
    # DEMO_MODE=1 is a convenience flag that forces "mock" regardless.
    llm_backend: str = os.getenv("LLM_BACKEND", "mock")
    llm_model: str = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")
    demo_mode: bool = os.getenv("DEMO_MODE", "1") == "1"

    # --- Service topology ------------------------------------------------
    orchestrator_port: int = int(os.getenv("ORCHESTRATOR_PORT", "8000"))
    agent_analyst_port: int = int(os.getenv("AGENT_ANALYST_PORT", "8101"))
    agent_compliance_port: int = int(os.getenv("AGENT_COMPLIANCE_PORT", "8102"))
    agent_summary_port: int = int(os.getenv("AGENT_SUMMARY_PORT", "8103"))
    mcp_server_port: int = int(os.getenv("MCP_SERVER_PORT", "8200"))

    # --- Governance ------------------------------------------------------
    audit_log_path: Path = Path(os.getenv("AUDIT_LOG_PATH", "./audit.jsonl"))

    def effective_backend(self) -> str:
        """Return the backend actually in use, taking DEMO_MODE into account."""
        if self.demo_mode:
            return "mock"
        return self.llm_backend


settings = Settings()
