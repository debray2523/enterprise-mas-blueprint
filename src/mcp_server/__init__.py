"""MCP-shaped tool server — manifest endpoint, invoke endpoint, audit hooks."""

from .server import app
from .tools import TOOLS, tool_manifest

__all__ = ["app", "TOOLS", "tool_manifest"]
