"""Append-only audit log.

Every decision the system takes — orchestration handoffs, agent invocations,
tool calls, policy checkpoints — flows through a single ``record`` function
that writes one JSON object per line to a JSONL file. This gives you:

* A tamper-evident event stream (append-only by convention)
* Trivial replay and post-hoc analysis with ``jq`` or pandas
* A compliance-grade trail that can be shipped straight to a SIEM

The format is intentionally minimal. If you need structured fields beyond
``event``, pass them as keyword arguments — they will be merged into the
record payload. Timestamps are UTC ISO-8601 with microsecond precision.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import settings


_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def record(event: str, *, trace_id: str | None = None, **fields: Any) -> str:
    """Append one event to the audit log and return the trace id.

    If no ``trace_id`` is supplied, a new uuid4 is generated so the caller
    can correlate subsequent events (e.g. tool calls within an agent run).
    """
    tid = trace_id or uuid.uuid4().hex
    entry = {
        "ts": _now(),
        "trace_id": tid,
        "event": event,
        **fields,
    }
    path = Path(settings.audit_log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(entry, default=str, ensure_ascii=False)
    with _LOCK:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    return tid


def read_all() -> list[dict[str, Any]]:
    """Read every entry from the log. Handy for tests and for the demo."""
    path = Path(settings.audit_log_path)
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
