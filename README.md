# Enterprise MAS Blueprint

> A minimal, working reference implementation of an **orchestrated multi-agent system** that combines the **Model Context Protocol (MCP)**, the **Agent-to-Agent (A2A) protocol**, and **production-grade governance** into a single coherent pattern.

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Status](https://img.shields.io/badge/status-reference%20implementation-green.svg)](#)

![Architecture stack](docs/01_header_stack.svg)

---

## Why this exists

Enterprises in 2026 have a growing problem that is not about model quality. It is about **agent composition**. A typical organisation running AI in production has five to ten specialised agents — customer service, sales qualification, document review, compliance, procurement, HR — each one doing its local job well, and none of them composing into a coherent whole.

This repository is a small, readable, **vendor-neutral** demonstration of the architectural pattern that fixes this, as formalised by Adimulam, Gupta & Kumar in *"The Orchestration of Multi-Agent Systems: Architectures, Protocols, and Enterprise Adoption"* ([arXiv:2601.13671](https://arxiv.org/abs/2601.13671), January 2026).

The pattern has three non-negotiable layers:

1. **An orchestration layer** that plans, sequences, and applies policy between agent invocations
2. **MCP** — the standard contract for how agents consume tools and data
3. **A2A** — the standard contract for how agents discover and delegate to each other

On top of those, a **governance envelope** — audit trails, policy checkpoints, explainability hooks, cost telemetry — that makes the system safe to run in a regulated environment.

This repo implements all four in under a thousand lines of Python. It is deliberately small. The point is to make the pattern **legible**, so you can fork it, adapt it to your domain, and extend it in the directions your business needs.

---

## The three-layer architecture

![Three-layer architecture](docs/03_three_layer_architecture.svg)

- **Orchestration layer** — plans the work, enforces policy, manages shared state, coordinates agents. Not itself an agent.
- **Specialised agents** — each one publishes an Agent Card at `/.well-known/agent.json` and exposes a uniform `/a2a/invoke` endpoint.
- **MCP tool bus** — the single, manifested entry point through which agents call enterprise tools. No bespoke integrations.
- **Governance envelope** — every orchestrator decision, agent invocation, and tool call writes a structured event to an append-only audit log, correlated by trace id.

---

## Quickstart

**Requirements:** Python 3.10+ — no API keys needed (the demo runs in `DEMO_MODE` by default using deterministic stub responses).

```bash
git clone https://github.com/<your-username>/enterprise-mas-blueprint.git
cd enterprise-mas-blueprint
pip install -r requirements.txt
python examples/run_demo.py
```

Expected output:

```
All services healthy. Sending sample document to orchestrator...

========================================================================
RESULT
========================================================================
Recommendation : APPROVE — no policy breaches detected
Summary        : Document contains 4 section(s) and 675 characters...
Trace id       : 32390e21c72440f98e0e76faa235b1c1
Findings       : 1

========================================================================
LAST 8 AUDIT-LOG EVENTS
========================================================================
  2026-04-19T13:56:16.923139+00:00  mcp.tool.result
  2026-04-19T13:56:16.925549+00:00  a2a.agent.result
  ...
```

The demo starts the MCP server, three agents, and the orchestrator as in-process threads, sends a sample document through the pipeline, and prints the recommendation plus the last few audit-log entries.

To inspect the full trail:

```bash
cat audit.jsonl | python -m json.tool
```

---

## The reference scenario

To make the pattern concrete without tying it to any vendor, industry, or proprietary domain, the implementation walks through a **generic document review pipeline**.

![Reference implementation](docs/04_reference_implementation.svg)

Three agents collaborate:

| Agent | Responsibility | Tools used (via MCP) |
|-------|----------------|----------------------|
| **Document analyst** | Extracts structure, facts, and section-level classification | `parse_document`, `classify_content` |
| **Compliance checker** | Validates the document against a policy registry and produces categorised findings | `lookup_policy` |
| **Summary generator** | Produces a final recommendation and human-readable summary | `summarize_findings` |

The orchestrator runs them in sequence (`analyst → compliance → summary`), applies a policy checkpoint between each step, and correlates every downstream event under a single trace id.

**Swap the scenario freely.** The same architecture applies to customer inquiry triage, invoice processing, contract analysis, RFP response, or any other enterprise workflow that combines extraction, validation, and synthesis. All you change are the three agents and the tool implementations — the orchestration, A2A, MCP, and governance layers stay put.

---

## Agent sprawl — the problem this pattern solves

![Agent sprawl](docs/02_agent_sprawl.svg)

Without a common protocol, every new agent brought into an enterprise generates bespoke point-to-point integrations. Five agents can mean ten custom integrations; ten agents can mean forty-five. And because none of those integrations is standardised, no single review board or audit function can reconstruct how a decision was arrived at across systems.

The MCP + A2A pattern bounds the problem. New agents plug in via their published Agent Card. New tools plug in via the MCP manifest. Integration complexity becomes linear in the number of components, and the audit trail is centralised by design.

---

## Project structure

```
enterprise-mas-blueprint/
├── src/
│   ├── config.py              Central settings, environment-driven
│   ├── orchestrator.py        Plan + policy + state + handoff
│   ├── agents/
│   │   ├── base.py            A2A-compliant FastAPI agent base
│   │   ├── analyst.py         Document analyst agent
│   │   ├── compliance.py      Compliance checker agent
│   │   └── summary.py         Summary generator agent
│   ├── mcp_server/
│   │   ├── server.py          MCP-shaped manifest + invoke endpoints
│   │   └── tools.py           Tool implementations (stubbed, swappable)
│   └── governance/
│       └── audit_log.py       Append-only JSONL event log
├── examples/
│   └── run_demo.py            End-to-end in-process demo
├── tests/
│   └── test_smoke.py          Unit tests for tools and agent logic
├── docs/                      Architecture diagrams (SVG)
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
```

---

## How the code maps to the paper

The paper formalises four orchestration responsibilities: *planning and policy*, *execution and control*, *state and knowledge*, *quality and operations*. In this implementation:

| Paper concept | Where it lives | What it does |
|---------------|----------------|--------------|
| Orchestration layer | [`src/orchestrator.py`](src/orchestrator.py) | Static plan, pre-step policy checkpoints, stateful payload passing |
| Model Context Protocol | [`src/mcp_server/server.py`](src/mcp_server/server.py) | Manifest endpoint, invoke endpoint, audit-logged tool dispatch |
| Agent-to-Agent Protocol | [`src/agents/base.py`](src/agents/base.py) | `/.well-known/agent.json` Agent Card, uniform `/a2a/invoke` endpoint |
| Governance & observability | [`src/governance/audit_log.py`](src/governance/audit_log.py) | Append-only JSONL with trace-id correlation |

---

## Extending the blueprint

Common next steps for a real deployment:

- **Swap the stub tools for real integrations.** `parse_document` → Azure Document Intelligence, AWS Textract, or Unstructured. `lookup_policy` → OPA, Cedar, or an internal policy registry.
- **Replace the static plan with a dynamic planner.** The orchestrator's `run_review` is deliberately hard-coded; production systems typically generate the plan with an LLM call or compile it from a DSL, then execute the plan against the same A2A and MCP substrates.
- **Move the audit log from JSONL to a SIEM or an event bus.** The `record` function is the only place that needs to change.
- **Add authentication to A2A and MCP endpoints.** The blueprint runs over plain HTTP for legibility; production deployments should put an authenticating gateway in front of every agent and the tool bus.
- **Add policy enforcement, not just checkpoints.** `_policy_checkpoint` currently records an event. In a real system it would evaluate a policy bundle and potentially block or re-route execution.

---

## Configuration

All settings are driven by environment variables (see [`src/config.py`](src/config.py) for defaults):

| Variable | Default | Purpose |
|----------|---------|---------|
| `DEMO_MODE` | `1` | Forces deterministic stub responses; set to `0` to use a real LLM backend |
| `LLM_BACKEND` | `mock` | `anthropic`, `openai`, or `mock` |
| `LLM_MODEL` | `claude-sonnet-4-20250514` | Model identifier |
| `AUDIT_LOG_PATH` | `./audit.jsonl` | Where governance events are written |
| `ORCHESTRATOR_PORT` | `8000` | Orchestrator port |
| `AGENT_*_PORT` | `8101`–`8103` | Agent ports |
| `MCP_SERVER_PORT` | `8200` | MCP server port |

---

## References

- **Primary paper:** Adimulam, A., Gupta, R., & Kumar, S. (2026). *The Orchestration of Multi-Agent Systems: Architectures, Protocols, and Enterprise Adoption.* arXiv:2601.13671. <https://arxiv.org/abs/2601.13671>
- **Model Context Protocol** — Anthropic's open standard for LLM-to-tool communication. <https://modelcontextprotocol.io>
- **Agent2Agent Protocol** — the Linux Foundation–hosted open protocol for agent peer coordination. <https://github.com/linuxfoundation/a2a>

---

## Contributing

This is a reference implementation. Contributions that keep the code **small and readable** are welcome — new tool examples, additional agent patterns (loops, branches, peer negotiation), richer governance hooks, and documentation improvements are all useful. Please keep pull requests focused and add a short description of the problem the change solves.

---

## License

MIT — see [`LICENSE`](./LICENSE). Fork it, adapt it, ship it.
