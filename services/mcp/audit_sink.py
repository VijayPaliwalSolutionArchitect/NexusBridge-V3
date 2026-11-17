"""
audit_sink.py — immutable audit log for every write decision (PRD F4/F7/§7).
Owner: SHIVAM ITCS · Doctrine: "the audit trail is the product's immune
system." Every approved AND denied write appends a row keyed by approval_id
with actor, timestamp, before/after diff, and the decision — append-only by
construction (no update path exists), so a compromised API process cannot
rewrite history through this interface.

Storage: MemoryAuditSink (SIMULATE/tests) or SqlAuditSink backed by the
audit_log table (migrations/audit_log.sql) provided by the api app — both
implement the same AppendOnly protocol.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AuditEntry:
    """One immutable audit row (frozen = cannot be mutated after creation)."""

    entry_id: str
    approval_id: str
    tenant_id: str
    actor: str
    actor_persona: str
    action: str            # create | update | approve | deny | tool_call
    table: str
    record_id: str
    diff: dict             # {"field": {"before": ..., "after": ...}}
    decision: str          # pending | approved | denied | blocked
    at: float = field(default_factory=time.time)
    trace_id: str = ""
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id, "approval_id": self.approval_id,
            "tenant_id": self.tenant_id, "actor": self.actor,
            "actor_persona": self.actor_persona, "action": self.action,
            "table": self.table, "record_id": self.record_id,
            "diff": self.diff, "decision": self.decision, "at": self.at,
            "trace_id": self.trace_id, "reason": self.reason,
        }


class AuditAppendOnly(Protocol):
    def append(self, entry: AuditEntry) -> None: ...
    def list(self, tenant_id: str | None = None, limit: int = 200) -> list[AuditEntry]: ...


class MemoryAuditSink:
    """Append-only in-process sink (SIMULATE + tests)."""

    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []

    def append(self, entry: AuditEntry) -> None:
        self._entries.append(entry)  # no removal API on purpose

    def list(self, tenant_id: str | None = None, limit: int = 200) -> list[AuditEntry]:
        out = [e for e in self._entries if not tenant_id or e.tenant_id == tenant_id]
        out.sort(key=lambda e: e.at, reverse=True)
        return out[:limit]


class JsonlAuditSink:
    """Append-only JSONL file sink for lightweight prod + local demos.

    WHY JSONL: line-append is atomic on POSIX for small lines, survives
    crashes without a DB, and is trivially tail-able by ops. Production with
    many tenants swaps to the SqlAuditSink the api app provides.
    """

    def __init__(self, path: str) -> None:
        self.path = path

    def append(self, entry: AuditEntry) -> None:
        import os

        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry.to_dict()) + "\n")  # one JSON object per line

    def list(self, tenant_id: str | None = None, limit: int = 200) -> list[AuditEntry]:
        import os

        if not os.path.exists(self.path):
            return []
        entries = []
        with open(self.path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if tenant_id and d.get("tenant_id") != tenant_id:
                    continue
                entries.append(AuditEntry(**d))
        entries.sort(key=lambda e: e.at, reverse=True)
        return entries[:limit]


def make_audit_sink(path: str = "") -> AuditAppendOnly:
    """Factory: path set → JSONL file sink; otherwise memory (SIMULATE)."""
    return JsonlAuditSink(path) if path else MemoryAuditSink()
