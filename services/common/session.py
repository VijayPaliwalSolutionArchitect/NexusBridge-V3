"""
session.py — tenant-scoped session + persona context (PRD §4.1 "permission-aware").
Owner: SHIVAM ITCS · Doctrine: sessions are the bridge between Entra SSO (F1)
and the permission model (who can read/write what, PRD §5.6).

A SessionContext is the ONLY object connectors/engine/guard-rail may trust:
it carries tenant_id, the resolved persona, group memberships, and which write
tools the user's roles permit. Everything downstream filters on these ids —
hard data-plane isolation (PRD §7) starts here.
"""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Optional

# Persona → capabilities (mirrors role_matrix in db; SIMULATE defaults)
# Deny-by-default: nothing is granted unless listed here or in the DB matrix.
PERSONA_CAPABILITIES: dict[str, dict] = {
    "reader": {"write_tools": [], "approver": False, "govern": False, "label": "Read-only user"},
    "sales_rep": {"write_tools": ["create_lead", "upsert_opportunity"], "approver": False, "govern": False, "label": "D365 sales rep"},
    "service_rep": {"write_tools": ["update_case", "create_lead"], "approver": False, "govern": False, "label": "D365 service rep"},
    "power_user": {"write_tools": ["upsert_opportunity", "update_case", "create_lead"], "approver": True, "govern": True, "label": "Dept power-user"},
    "sysadmin": {"write_tools": ["upsert_opportunity", "update_case", "create_lead", "*"], "approver": True, "govern": True, "label": "SHIVAM admin"},
    "unauthenticated": {"write_tools": [], "approver": False, "govern": False, "label": "Not signed in"},
}


@dataclass
class SessionContext:
    """Everything the pipeline knows about the caller. Immutable by convention.

    WHY immutable: connectors and the guard rail cache filtered results keyed
    by these values; mutation mid-request would break isolation invariants.
    """

    tenant_id: str
    user_id: str
    persona: str = "reader"
    display_name: str = "Team Member"
    groups: list[str] = field(default_factory=list)
    scopes: list[str] = field(default_factory=list)   # allowed folders/tables
    authenticated: bool = True
    issued_at: float = field(default_factory=time.time)

    # ---- capability helpers ---------------------------------------------------
    @property
    def write_tools(self) -> list[str]:
        caps = PERSONA_CAPABILITIES.get(self.persona, PERSONA_CAPABILITIES["reader"])
        return list(caps["write_tools"])

    @property
    def can_approve(self) -> bool:
        return bool(PERSONA_CAPABILITIES.get(self.persona, {}).get("approver"))

    @property
    def can_govern(self) -> bool:
        return bool(PERSONA_CAPABILITIES.get(self.persona, {}).get("govern"))

    def may_read_scope(self, scope: str) -> bool:
        """Scope ACL check (self-serve governance scopes, §4.5)."""
        if not self.scopes:
            return True  # no scope restriction configured → allow (doc-level ACL still applies)
        return scope in self.scopes or "*" in self.scopes

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "SessionContext":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def anonymous() -> SessionContext:
    """Fallback session for unauthenticated probes (only health endpoints)."""
    return SessionContext(tenant_id="system", user_id="system", persona="unauthenticated", authenticated=False)


def dev_session(tenant_id: str = "tenant-1", persona: str = "power_user") -> SessionContext:
    """SIMULATE-mode developer session (no Entra round-trip needed)."""
    return SessionContext(
        tenant_id=tenant_id,
        user_id="dev-user-1",
        persona=persona,
        display_name="Dev User",
        groups=["nexusbridge-dev"],
        scopes=["*"],
    )


def persona_by_groups(groups: list[str]) -> str:
    """F1 glue: Entra group membership → persona (PRD §2.2 personas).

    ORDER MATTERS: first match wins; sysadmin > power_user > reps > reader.
    In prod the mapping lives in the role_matrix table (admin-configurable),
    this is the SIMULATE/default resolver.
    """
    g = [x.lower() for x in groups]
    if any(x in g for x in ("nexus-sysadmin", "shivam-admin")):
        return "sysadmin"
    if "nexus-power-user" in g or "dept-power-user" in g:
        return "power_user"
    if any(x in g for x in ("d365-sales", "sales")):
        return "sales_rep"
    if any(x in g for x in ("d365-service", "support")):
        return "service_rep"
    return "reader"
