"""Structured audit trail.

Every pipeline step emits a JSON line: who (agent), what (event), when,
and payload digest. In regulated deployments this stream feeds the
observability stack (CloudWatch / OTEL via AgentCore); locally it goes
to stderr so demo output stays clean.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import uuid
from typing import Any


class AuditTrail:
    def __init__(self, run_id: str | None = None, stream=None):
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.stream = stream or sys.stderr
        self.events: list[dict[str, Any]] = []

    def emit(self, agent: str, event: str, **payload: Any) -> None:
        entry = {
            "run_id": self.run_id,
            "ts": round(time.time(), 3),
            "agent": agent,
            "event": event,
            **payload,
        }
        self.events.append(entry)
        print(json.dumps(entry, ensure_ascii=False, default=str), file=self.stream)

    @staticmethod
    def digest(text: str) -> str:
        """Stable content fingerprint so documents can be referenced without embedding them."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
