"""
guard_rail.py — DENY-BY-DEFAULT write guard rail for the MCP tool server (F4).
Owner: SHIVAM ITCS · Doctrine: writes are privileges, not capabilities. A tool
call is only actionable when ALL of these hold:
   1. the tool name is allow-listed for the caller's persona (role→tool matrix),
   2. the target record's scope is inside the caller's approved scopes,
   3. the call carries a valid approval intent id issued by approval_intent.py
      (i.e. the human-in-the-loop gate has passed — PRD F4 "human confirmation
      for writes") — enforced at EXECUTION time, not at tool-call time.

This module holds the POLICY. The mcp_server holds the TOOLS. The API
approvals router holds EXECUTION. No single layer can mutate Dataverse alone.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Role → tool matrix. PRD F4 + services/common/session.py PERSONA_CAPABILITIES
# stay in sync — this matrix is the authoritative write-side table and the
# admin panel's "write-tool toggles per role" (PRD §5.5) edits it at runtime.
# Deny-by-default: anything not listed here is DENIED for that role.
# ---------------------------------------------------------------------------
ROLE_TOOL_MATRIX: dict[str, set[str]] = {
    "sales_rep": {"upsert_opportunity", "create_lead", "update_case"},
    "service_rep": {"update_case", "create_lead"},
    "sysadmin": {"upsert_opportunity", "update_case", "create_lead"},
    # readers / viewers intentionally absent — their set is empty = zero writes
}

# Tables the tool server may touch, with the scope-ish guard each record lives
# under (mirrors connector RecordResult.scope; used for scope confinement).
WRITABLE_TABLES: dict[str, str] = {
    "opportunity": "sales",
    "incident": "support",
    "lead": "sales",
}


@dataclass(frozen=True)
class GuardDecision:
    allowed: bool
    reason: str
    tool: str
    persona: str

    def to_dict(self) -> dict:
        return {"allowed": self.allowed, "reason": self.reason, "tool": self.tool, "persona": self.persona}


class GuardRail:
    """Stateless policy engine — call it from the tool server AND the API's
    approval-execution path so both sides hit the identical decision logic."""

    def __init__(self, matrix: dict[str, set[str]] | None = None) -> None:
        # mutable copy: the admin console mutates the matrix live (PRD §5.5)
        self.matrix = {k: set(v) for k, v in (matrix or ROLE_TOOL_MATRIX).items()}

    # ------------------------------------------------------------------ checks
    def check_tool(self, session: Any, tool: str) -> GuardDecision:
        """Role→tool allow-list check (deny-by-default for unknown roles)."""
        persona = getattr(session, "persona", "anonymous")
        allowed = self.matrix.get(persona, set())
        if not allowed:
            return GuardDecision(False, f"persona '{persona}' has no write tools (deny-by-default)", tool, persona)
        if tool not in allowed:
            return GuardDecision(False, f"tool '{tool}' not permitted for persona '{persona}'", tool, persona)
        return GuardDecision(True, "tool permitted by role matrix", tool, persona)

    def check_scope(self, session: Any, table: str, record_scope: str = "") -> GuardDecision:
        """Write-scope confinement: record scope must be inside the caller's
        approved scopes (PRD §5.5 governance scopes). Empty caller scopes = no
        writes anywhere, ever."""
        scopes = set(getattr(session, "scopes", []) or [])
        guard_scope = WRITABLE_TABLES.get(table, "")
        needed = record_scope or guard_scope
        if "*" in scopes:
            return GuardDecision(True, "unrestricted scope (admin)", table, getattr(session, "persona", "?"))
        if not needed or needed not in scopes:
            return GuardDecision(False, f"scope '{needed}' not in caller scopes {sorted(scopes)}", table, getattr(session, "persona", "?"))
        return GuardDecision(True, f"scope '{needed}' permitted", table, getattr(session, "persona", "?"))

    def authorize(self, session: Any, tool: str, table: str, record_scope: str = "") -> GuardDecision:
        """Compose tool + scope checks into ONE decision — the only entrypoint
        the tool server and approval executor should call."""
        d1 = self.check_tool(session, tool)
        if not d1.allowed:
            return d1
        d2 = self.check_scope(session, table, record_scope)
        if not d2.allowed:
            return d2
        # Require a real, non-anonymous actor (audit chaining, F4/§7)
        if not getattr(session, "user_id", "") or getattr(session, "user_id", "") == "anonymous":
            return GuardDecision(False, "writes require an authenticated actor", tool, getattr(session, "persona", "?"))
        return GuardDecision(
            True,
            f"authorized: persona={getattr(session, 'persona', '?')} tool={tool} table={table} scope={record_scope or WRITABLE_TABLES.get(table, '?')}",
            tool, getattr(session, "persona", "?"),
        )
