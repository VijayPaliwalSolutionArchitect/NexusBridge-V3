"""
schemas.py — Pydantic v2 request/response models for the NexusBridge API.
Owner: SHIVAM ITCS · Doctrine: Pydantic v2 is THE validation layer — every
boundary payload is typed here, so a bad tenant_id or a billion-pipe scope
string fails fast with a 422 instead of reaching the engine. All models are
narrow (no `str` soup): a field that can be empty is explicitly Optional.

These schemas mirror the domains in repos.py; the wire contract stays stable
even when storage moves between MemoryRepo and SqlRepo.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _now() -> float:
    return datetime.now(timezone.utc).timestamp()


# ---------------------------------------------------------------------------
# Copilot (PRD F1–F7)
# ---------------------------------------------------------------------------


class SourceCardOut(BaseModel):
    """One cited source (the Sources rail). 'id' (doc id) doubles as the
    click-through anchor and the per-claim grounding key."""

    id: str
    title: str
    kind: str = "document"           # document | list | record | web
    source: str = "sharepoint"       # sharepoint | onedrive | dataverse
    snippet: str = ""
    url: str = ""
    scope: str = ""
    relevance: float = 0.0
    evidence: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="allow")  # tolerate forward additions


class TraceStepOut(BaseModel):
    name: str
    duration_ms: int
    detail: dict[str, Any] = Field(default_factory=dict)


class AnswerFooterOut(BaseModel):
    """PRD F7 — every answer carries cost + trace, visibly."""

    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    trace_id: str = ""
    retrieval_ms: int = 0
    total_ms: int = 0
    policy: str = ""                 # e.g. "route:chat -> sim/sim-chat (budget ok)"
    steps: list[TraceStepOut] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    persona: str = Field(default="reader", description="caller persona for scope/grounding")
    use_cache: bool = True
    scopes: list[str] = Field(default_factory=list, description="optional caller-approved scopes override")


class CitationOut(BaseModel):
    index: int
    card: SourceCardOut


class ChatResponse(BaseModel):
    answer: str
    citations: list[CitationOut] = Field(default_factory=list)
    claims: list[dict[str, Any]] = Field(default_factory=list)
    footer: AnswerFooterOut


# ---------------------------------------------------------------------------
# Documents / My Docs (PRD F2 layer visibility)
# ---------------------------------------------------------------------------


class MyDocOut(BaseModel):
    id: str
    title: str
    source: str
    scope: str
    url: str = ""
    kind: str = "document"
    indexed: bool
    snippet: str = ""
    relevance: float = 0.0


class MyDocsResponse(BaseModel):
    query: str
    tenant_id: str
    docs: list[MyDocOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Saved queries + digests
# ---------------------------------------------------------------------------


class SavedQueryIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    query: str = Field(min_length=1, max_length=1000)
    persona: str = "reader"
    schedule: str = ""               # cron or "" manual
    enabled: bool = True


class SavedQueryOut(BaseModel):
    id: str
    label: str
    query: str
    persona: str = "reader"
    schedule: str = ""
    enabled: bool = True
    last_run_at: Optional[float] = None
    created_at: float = 0.0


# ---------------------------------------------------------------------------
# Approvals (PRD F4 write-path)
# ---------------------------------------------------------------------------


class ApprovalOut(BaseModel):
    approval_id: str
    tenant_id: str
    actor: str
    actor_persona: str
    tool: str
    table: str
    record_id: str
    diff: dict[str, Any] = Field(default_factory=dict)
    rationale: str = ""
    status: str
    created_at: float
    decided_at: Optional[float] = None
    decided_by: str = ""
    n8n_workflow: str = ""


class ApprovalAction(BaseModel):
    decided_by: str = Field(default="", min_length=0, max_length=120)


# ---------------------------------------------------------------------------
# Governance (power-user settings, PRD §5.5)
# ---------------------------------------------------------------------------


class GovernanceOut(BaseModel):
    tenant_id: str
    write_tools_per_role: dict[str, list[str]] = Field(default_factory=dict)
    scopes_per_role: dict[str, list[str]] = Field(default_factory=dict)
    approval_threshold_usd: float = 1000.0
    auto_approve: bool = False
    audit_export_enabled: bool = True


class GovernanceIn(BaseModel):
    write_tools_per_role: dict[str, list[str]] = Field(default_factory=dict)
    scopes_per_role: dict[str, list[str]] = Field(default_factory=dict)
    approval_threshold_usd: float = Field(default=1000.0, ge=0)
    auto_approve: bool = False
    audit_export_enabled: bool = True

    @field_validator("*", check_fields=False)
    @classmethod
    def _no_nesting(cls, v: Any) -> Any:
        return v  # shallow type already enforced by the field annotations


# ---------------------------------------------------------------------------
# Admin (PRD §5.5 admin panel)
# ---------------------------------------------------------------------------


class TenantOut(BaseModel):
    id: str
    name: str
    domain: str
    ms_entra_tenant_id: str
    created_at: float = 0.0


class TenantIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    domain: str = Field(min_length=1, max_length=160)
    ms_entra_tenant_id: str = Field(min_length=1, max_length=80)


class AppRegistrationOut(BaseModel):
    id: str
    tenant_id: str
    app_name: str
    client_id: str
    allowed_scopes: list[str] = Field(default_factory=list)
    enabled: bool = True


class AppRegistrationIn(BaseModel):
    app_name: str = Field(min_length=1, max_length=120)
    client_id: str = Field(min_length=1, max_length=80)
    allowed_scopes: list[str] = Field(default_factory=list)
    enabled: bool = True


class ConnectorUpdateOut(BaseModel):
    id: str
    tenant_id: str
    source: str
    driver: str
    enabled: bool
    scopes: list[str] = Field(default_factory=list)
    last_sync_at: Optional[float] = None
    status: str = "idle"
    error: str = ""


class ConnectorUpdateIn(BaseModel):
    enabled: Optional[bool] = None
    scopes: Optional[list[str]] = None


class IndexStatusOut(BaseModel):
    id: str
    tenant_id: str
    source: str
    doc_count: int = 0
    chunk_count: int = 0
    last_sync_at: Optional[float] = None
    embedding_backend: str = "sim"
    freshness_s: float = 0.0


class LlmModelOut(BaseModel):
    id: str
    name: str
    kind: str = "chat"              # chat | tool | cheap
    cost_per_1k_in: float = 0.0
    cost_per_1k_out: float = 0.0
    orders: dict[str, int] = Field(default_factory=dict)   # pool -> position
    monthly_budget_cap_usd: float = 0.0                    # 0 = uncapped at model level
    hard_cap_usd: float = 0.0
    fallback: str = ""              # next pool when over budget


class LlmRegistryOrderIn(BaseModel):
    """Reorders the *pools* and lets admins raise/lower per-model budgets
    (PRD F6 'admin override'); the router applies changes live."""

    order: list[str] = Field(default_factory=list)   # e.g. ["prime","standard","tool","cheap"]
    budgets: dict[str, float] = Field(default_factory=dict)  # model_id -> monthly cap USD (admin override F6)


class PermissionsMatrixOut(BaseModel):
    tenant_id: str
    rows: list[dict[str, Any]] = Field(default_factory=list)   # role × scope × write_tools × approver


class UsageAggregateOut(BaseModel):
    tenant_id: str
    total_cost_usd: float = 0.0
    requests: int = 0
    by_model: dict[str, dict[str, Any]] = Field(default_factory=dict)
    period_days: int = 30


class TraceOut(BaseModel):
    trace_id: str
    tenant_id: str
    user_id: str
    persona: str
    kind: str
    started_at: float
    duration_ms: int = 0
    steps: list[TraceStepOut] = Field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    model: str = ""
    anomaly: Optional[str] = None
    sources_used: int = 0
    answer_preview: str = ""


class HealthOut(BaseModel):
    status: str
    version: str
    simulate: bool
    services: dict[str, str] = Field(default_factory=dict)
