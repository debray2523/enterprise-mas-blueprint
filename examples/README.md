# Examples

## `run_demo.py`

Starts the MCP server, three agents, and the orchestrator as in-process threads, sends a sample document through the full pipeline, and prints:

1. The final recommendation and summary
2. The trace id linking every event in the audit log
3. The most recent audit-log entries

Run from the repository root:

```bash
python examples/run_demo.py
```

No API keys are required — the default configuration runs in `DEMO_MODE` with deterministic stub tool implementations.

After the demo finishes, the full audit trail is on disk:

```bash
cat audit.jsonl | python -m json.tool
```

Every orchestrator step, agent invocation, MCP tool call, and policy checkpoint is there, correlated by trace id.
