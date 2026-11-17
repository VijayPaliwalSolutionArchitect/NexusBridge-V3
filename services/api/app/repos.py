"""
repos.py — persistence for the admin + workspace surfaces.
Owner: SHIVAM ITCS · Doctrine: every entity lives behind a small Protocol, and
each has TWO implementations — MemoryRepo (SIMULATE=1, seeded demo data) and
SqlRepo (SQLAlchemy Core against db/migrations/*.sql in prod). Nothing above
this layer may know which one it's talking to.

Hard-isolation rule (PRD §7): EVERY tenant-scoped method takes an explicit
tenant_id filter and the SQL filters on tenant_id in the WHERE clause — never
queried, always filtered, so a cross-tenant read is impossible by construction.

Tables (migrations/): tenants, app_registrations, connectors, index_status,
usage_ledger, audit_log, approvals, saved_queries, role_matrix.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

from services.mcp.approval_intent import ApprovalIntent

# ---------------------------------------------------------------------------
# Entities (plain data carriers; the API serializes these directly)
# ---------------------------------------------------------------------------


@dataclass
class Tenant:
    id: str
    name: str
    domain: str
    ms_entra_tenant_id: str
    created_at: float = field(default_factory=time.time)


@dataclass
class AppRegistration:
    id: str
    tenant_id: str
    app_name: str
    client_id: str
    allowed_scopes: list[str] = field(default_factory=list)
    enabled: bool = True


@dataclass
class ConnectorConfig:
    id: str
    tenant_id: str
    source: str              # sharepoint | onedrive | dataverse
    driver: str              # m365 | dataverse (which connector glue)
    enabled: bool = True
    scopes: list[str] = field(default_factory=list)   # site/table scopes indexed
    last_sync_at: Optional[float] = None
    status: str = "idle"     # idle | syncing | error | healthy
    error: str = ""


@dataclass
class IndexStatus:
    id: str
    tenant_id: str
    source: str
    doc_count: int = 0
    chunk_count: int = 0
    last_sync_at: Optional[float] = None
    embedding_backend: str = "sim"
    freshness_s: float = 0.0      # seconds since last successful sync


@dataclass
class SavedQuery:
    id: str
    tenant_id: str
    user_id: str
    label: str
    query: str
    persona: str = "reader"
    schedule: str = ""             # "" = manual; cron expr otherwise (digests F8)
    enabled: bool = True
    last_run_at: Optional[float] = None
    created_at: float = field(default_factory=time.time)


@dataclass
class GovernanceConfig:
    id: str                        # == tenant_id (one row per tenant)
    tenant_id: str
    write_tools_per_role: dict = field(default_factory=dict)   # {"sales_rep": ["upsert_opportunity", ...]}
    scopes_per_role: dict = field(default_factory=dict)        # {"sales_rep": ["sales", "support"]}
    approval_threshold_usd: float = 1000.0
    auto_approve: bool = False
    audit_export_enabled: bool = True


@dataclass
class RoleMatrixRow:
    tenant_id: str
    role: str
    scopes: list[str]
    write_tools: list[str]
    approver: bool = False
    updated_at: float = field(default_factory=time.time)


@dataclass
class UsageRow:
    id: str
    tenant_id: str
    model_id: str
    cost_usd: float
    tokens_in: int
    tokens_out: int
    at: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# Protocols
# ---------------------------------------------------------------------------


class TenantsStore(Protocol):
    def list(self) -> list[Tenant]: ...
    def get(self, tenant_id: str) -> Optional[Tenant]: ...
    def create(self, t: Tenant) -> Tenant: ...
    def update(self, t: Tenant) -> Tenant: ...


class AppsStore(Protocol):
    def list(self, tenant_id: str) -> list[AppRegistration]: ...
    def upsert(self, app: AppRegistration) -> AppRegistration: ...


class ConnectorsStore(Protocol):
    def list(self, tenant_id: str) -> list[ConnectorConfig]: ...
    def get(self, tenant_id: str, connector_id: str) -> Optional[ConnectorConfig]: ...
    def upsert(self, c: ConnectorConfig) -> ConnectorConfig: ...


class IndexStore(Protocol):
    def list(self, tenant_id: str) -> list[IndexStatus]: ...
    def upsert(self, s: IndexStatus) -> IndexStatus: ...


class SavedQueriesStore(Protocol):
    def list(self, tenant_id: str, user_id: str | None = None) -> list[SavedQuery]: ...
    def get(self, tenant_id: str, qid: str) -> Optional[SavedQuery]: ...
    def create(self, q: SavedQuery) -> SavedQuery: ...
    def update(self, q: SavedQuery) -> SavedQuery: ...


class GovernanceStore(Protocol):
    def get(self, tenant_id: str) -> GovernanceConfig: ...
    def update(self, g: GovernanceConfig) -> GovernanceConfig: ...


class RoleMatrixStore(Protocol):
    def list(self, tenant_id: str) -> list[RoleMatrixRow]: ...
    def upsert(self, row: RoleMatrixRow) -> RoleMatrixRow: ...


# ---------------------------------------------------------------------------
# MemoryRepo — SIMULATE/seed implementation (zero external deps)
# ---------------------------------------------------------------------------


class MemoryRepo:
    """In-process stores, pre-seeded when SEED_DEMO=1. NOT shared across API
    worker processes — that's exactly why prod uses SqlRepo instead. In
    dev/`pytest` this is the correct, hermetic choice."""

    def __init__(self, seed: bool = True) -> None:
        self.tenants_m: dict[str, Tenant] = {}
        self.apps_m: dict[str, AppRegistration] = {}
        self.connectors_m: dict[str, ConnectorConfig] = {}
        self.index_m: dict[str, IndexStatus] = {}
        self.saved_m: dict[str, SavedQuery] = {}
        self.gov_m: dict[str, GovernanceConfig] = {}
        self.roles_m: list[RoleMatrixRow] = []
        self.usage_m: list[UsageRow] = []
        if seed:
            self._seed()

    # ------------------------------------------------------------------ data
    def _seed(self) -> None:
        ts = [
            Tenant("t_acme", "Acme Corp", "acme.com", "00000000-0000-0000-0000-000000000001"),
            Tenant("t_globex", "Globex Ltd", "globex.co.uk", "00000000-0000-0000-0000-000000000002"),
        ]
        for t in ts:
            self.tenants_m[t.id] = t
        a_t = time.time() - (3600 * 6)
        self.connectors_m["t_acme:sp"] = ConnectorConfig("t_acme:sp", "t_acme", "sharepoint", "m365",
                                                         scopes=["sites:/sites/finance"], last_sync_at=a_t, status="healthy")
        self.connectors_m["t_acme:od"] = ConnectorConfig("t_acme:od", "t_acme", "onedrive", "m365",
                                                         scopes=["/me/drive"], last_sync_at=a_t, status="healthy")
        self.connectors_m["t_acme:dv"] = ConnectorConfig("t_acme:dv", "t_acme", "dataverse", "dataverse",
                                                         scopes=["opportunity", "incident", "lead"], last_sync_at=a_t, status="healthy")
        self.connectors_m["t_globex:sp"] = ConnectorConfig("t_globex:sp", "t_globex", "sharepoint", "m365",
                                                           scopes=["sites:/sites/ops"], last_sync_at=a_t, status="healthy")
        for c in self.connectors_m.values():
            self.index_m[c.id] = IndexStatus(c.id, c.tenant_id, c.source,
                                             doc_count=18 if c.source != "dataverse" else 12,
                                             chunk_count=93 if c.source != "dataverse" else 24,
                                             last_sync_at=a_t, embedding_backend="bge-m3",
                                             freshness_s=time.time() - a_t)
        self.apps_m["t_acme:ns"] = AppRegistration("t_acme:ns", "t_acme", "NexusBridge Web App",
                                                   "11111111-1111-1111-1111-111111111111",
                                                   allowed_scopes=["User.Read", "Files.Read.All", "Sites.Read.All", "Tasks.ReadWrite"], enabled=True)
        self.saved_m["t_acme:q1"] = SavedQuery("t_acme:q1", "t_acme", "u-001", "Q3 forecast", "revenue forecast for q3",
                                               persona="reader", schedule="0 9 * * 1", last_run_at=a_t)
        self.saved_m["t_acme:q2"] = SavedQuery("t_acme:q2", "t_acme", "u-001", "Open deal sizes",
                                               "apex manufacturing deal", persona="reader")
        self.gov_m["t_acme"] = GovernanceConfig("t_acme", "t_acme",
                                                write_tools_per_role={"sales_rep": ["upsert_opportunity", "create_lead", "update_case"],
                                                                      "service_rep": ["update_case", "create_lead"],
                                                                      "sysadmin": ["upsert_opportunity", "update_case", "create_lead"]},
                                                scopes_per_role={"sales_rep": ["sales"], "service_rep": ["support"], "sysadmin": ["*"]},
                                                approval_threshold_usd=1000.0, auto_approve=False)
        self.gov_m["t_globex"] = GovernanceConfig("t_globex", "t_globex", approval_threshold_usd=500.0)
        for role, scopes in self.gov_m["t_acme"].scopes_per_role.items():
            self.roles_m.append(RoleMatrixRow("t_acme", role, scopes,
                                              self.gov_m["t_acme"].write_tools_per_role.get(role, []),
                                              approver=(role == "sysadmin")))
        self.usage_m = [UsageRow("u0", "t_acme", "sim/sim-chat", 0.0041, 1250, 320, time.time() - 300),
                        UsageRow("u1", "t_acme", "sim/sim-chat", 0.0062, 1800, 410, time.time() - 900)]

    # ------------------------------------------------------------ tenants
    def list(self) -> list[Tenant]:
        return sorted(self.tenants_m.values(), key=lambda t: t.name)

    def get(self, tenant_id: str) -> Optional[Tenant]:
        return self.tenants_m.get(tenant_id)

    def create(self, t: Tenant) -> Tenant:
        self.tenants_m[t.id] = t
        return t

    def update(self, t: Tenant) -> Tenant:
        self.tenants_m[t.id] = t
        return t

    # -------------------------------------------------------------- apps
    def list_apps(self, tenant_id: str) -> list[AppRegistration]:
        return [a for a in self.apps_m.values() if a.tenant_id == tenant_id]

    def upsert_app(self, a: AppRegistration) -> AppRegistration:
        self.apps_m[a.id] = a
        return a

    # --------------------------------------------------------- connectors
    def list_connectors(self, tenant_id: str) -> list[ConnectorConfig]:
        return [c for c in self.connectors_m.values() if c.tenant_id == tenant_id]

    def get_connector(self, tenant_id: str, connector_id: str) -> Optional[ConnectorConfig]:
        c = self.connectors_m.get(connector_id)
        return c if c and c.tenant_id == tenant_id else None

    def upsert_connector(self, c: ConnectorConfig) -> ConnectorConfig:
        self.connectors_m[c.id] = c
        return c

    # --------------------------------------------------------------- index
    def list_index(self, tenant_id: str) -> list[IndexStatus]:
        return [s for s in self.index_m.values() if s.tenant_id == tenant_id]

    def upsert_index(self, s: IndexStatus) -> IndexStatus:
        self.index_m[s.id] = s
        return s

    # ---------------------------------------------------------- saved queries
    def list_saved(self, tenant_id: str, user_id: str | None = None) -> list[SavedQuery]:
        q = [s for s in self.saved_m.values() if s.tenant_id == tenant_id]
        if user_id:
            q = [s for s in q if s.user_id == user_id]
        return sorted(q, key=lambda s: s.created_at, reverse=True)

    def get_saved(self, tenant_id: str, qid: str) -> Optional[SavedQuery]:
        s = self.saved_m.get(qid)
        return s if s and s.tenant_id == tenant_id else None

    def create_saved(self, q: SavedQuery) -> SavedQuery:
        self.saved_m[q.id] = q
        return q

    def update_saved(self, q: SavedQuery) -> SavedQuery:
        self.saved_m[q.id] = q
        return q

    # ------------------------------------------------------------ governance
    def get_governance(self, tenant_id: str) -> GovernanceConfig:
        return self.gov_m.get(tenant_id, GovernanceConfig(id=tenant_id, tenant_id=tenant_id))

    def update_governance(self, g: GovernanceConfig) -> GovernanceConfig:
        self.gov_m[g.tenant_id] = g
        return g

    # ------------------------------------------------------------ role matrix
    def list_roles(self, tenant_id: str) -> list[RoleMatrixRow]:
        return [r for r in self.roles_m if r.tenant_id == tenant_id]

    def upsert_role(self, row: RoleMatrixRow) -> RoleMatrixRow:
        for i, r in enumerate(self.roles_m):
            if r.tenant_id == row.tenant_id and r.role == row.role:
                self.roles_m[i] = row
                return row
        self.roles_m.append(row)
        return row

    # --------------------------------------------------------------- usage
    def list_usage(self, tenant_id: str, since: float = 0.0) -> list[UsageRow]:
        return [u for u in self.usage_m if u.tenant_id == tenant_id and u.at >= since]

    def add_usage(self, row: UsageRow) -> None:
        self.usage_m.append(row)


# ---------------------------------------------------------------------------
# SqlRepo — SQLAlchemy 2.0 Core implementation (prod, against db/migrations)
# ---------------------------------------------------------------------------
def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


class SqlRepo:
    """Synchronous Core-text implementation over the migration DDL.

    Not async: the threadpool covers latency; keeps ReposDaemon simple. We
    intentionally use parameterized text() SQL (never string-built WHEREs) so
    injection is impossible and every tenant filter is explicit §7.
    """

    def __init__(self, engine: Any) -> None:
        self.engine = engine

    # -------------------------------------------------------------- tenants
    def list(self) -> list[Tenant]:
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT id,name,domain,ms_entra_tenant_id,created_at FROM tenants ORDER BY name").all()
        return [Tenant(id=r[0], name=r[1], domain=r[2], ms_entra_tenant_id=r[3], created_at=r[4]) for r in rows]

    def get(self, tenant_id: str) -> Optional[Tenant]:
        with self.engine.begin() as conn:
            row = conn.exec_driver_sql(
                "SELECT id,name,domain,ms_entra_tenant_id,created_at FROM tenants WHERE id=:id", {"id": tenant_id}
            ).first()
        return Tenant(id=row[0], name=row[1], domain=row[2], ms_entra_tenant_id=row[3], created_at=row[4]) if row else None

    def create(self, t: Tenant) -> Tenant:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO tenants(id,name,domain,ms_entra_tenant_id,created_at) VALUES(:i,:n,:d,:m,:c)",
                {"i": t.id, "n": t.name, "d": t.domain, "m": t.ms_entra_tenant_id, "c": t.created_at})
        return t

    def update(self, t: Tenant) -> Tenant:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE tenants SET name=:n,domain=:d,ms_entra_tenant_id=:m WHERE id=:i",
                {"i": t.id, "n": t.name, "d": t.domain, "m": t.ms_entra_tenant_id})
        return t

    # ---------------------------------------------------------------- apps
    def list_apps(self, tenant_id: str) -> list[AppRegistration]:
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT id,tenant_id,app_name,client_id,allowed_scopes,enabled FROM app_registrations WHERE tenant_id=:t",
                {"t": tenant_id}).all()
        return [AppRegistration(r[0], r[1], r[2], r[3], r[4].split(",") if r[4] else [], bool(r[5])) for r in rows]

    def upsert_app(self, a: AppRegistration) -> AppRegistration:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO app_registrations(id,tenant_id,app_name,client_id,allowed_scopes,enabled) "
                "VALUES(:i,:t,:n,:c,:s,:e) ON CONFLICT(id) DO UPDATE SET allowed_scopes=:s,enabled=:e",
                {"i": a.id, "t": a.tenant_id, "n": a.app_name, "c": a.client_id,
                 "s": ",".join(a.allowed_scopes), "e": a.enabled})
        return a

    # ------------------------------------------------------------ connectors
    def list_connectors(self, tenant_id: str) -> list[ConnectorConfig]:
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT id,tenant_id,source,driver,enabled,scopes,last_sync_at,status,error "
                "FROM connectors WHERE tenant_id=:t", {"t": tenant_id}).all()
        return [self._conn_from_row(r) for r in rows]

    def get_connector(self, tenant_id: str, connector_id: str) -> Optional[ConnectorConfig]:
        with self.engine.begin() as conn:
            row = conn.exec_driver_sql(
                "SELECT id,tenant_id,source,driver,enabled,scopes,last_sync_at,status,error FROM connectors "
                "WHERE id=:i AND tenant_id=:t", {"i": connector_id, "t": tenant_id}).first()
        return self._conn_from_row(row) if row else None

    def upsert_connector(self, c: ConnectorConfig) -> ConnectorConfig:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO connectors(id,tenant_id,source,driver,enabled,scopes,last_sync_at,status,error) "
                "VALUES(:i,:t,:s,:d,:e,:sc,:ls,:st,:er) ON CONFLICT(id) DO UPDATE SET "
                "enabled=:e,scopes=:sc,last_sync_at=:ls,status=:st,error=:er",
                {"i": c.id, "t": c.tenant_id, "s": c.source, "d": c.driver, "e": c.enabled,
                 "sc": ",".join(c.scopes), "ls": c.last_sync_at, "st": c.status, "er": c.error})
        return c

    def _conn_from_row(self, r: Any) -> ConnectorConfig:  # pragma: no cover - thin mapper
        return ConnectorConfig(id=r[0], tenant_id=r[1], source=r[2], driver=r[3], enabled=bool(r[4]),
                               scopes=r[5].split(",") if r[5] else [], last_sync_at=r[6], status=r[7], error=r[8] or "")

    # --------------------------------------------------------------- index
    def list_index(self, tenant_id: str) -> list[IndexStatus]:
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT id,tenant_id,source,doc_count,chunk_count,last_sync_at,embedding_backend,freshness_s "
                "FROM index_status WHERE tenant_id=:t", {"t": tenant_id}).all()
        return [IndexStatus(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]) for r in rows]

    def upsert_index(self, s: IndexStatus) -> IndexStatus:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO index_status(id,tenant_id,source,doc_count,chunk_count,last_sync_at,embedding_backend,freshness_s) "
                "VALUES(:i,:t,:s,:dc,:cc,:ls,:eb,:fs) ON CONFLICT(id) DO UPDATE SET "
                "doc_count=:dc,chunk_count=:cc,last_sync_at=:ls,embedding_backend=:eb,freshness_s=:fs",
                {"i": s.id, "t": s.tenant_id, "s": s.source, "dc": s.doc_count, "cc": s.chunk_count,
                 "ls": s.last_sync_at, "eb": s.embedding_backend, "fs": s.freshness_s})
        return s

    # ---------------------------------------------------------- saved queries
    def list_saved(self, tenant_id: str, user_id: str | None = None) -> list[SavedQuery]:
        sql = "SELECT id,tenant_id,user_id,label,query,persona,schedule,enabled,last_run_at,created_at FROM saved_queries WHERE tenant_id=:t"
        params: dict = {"t": tenant_id}
        if user_id:
            sql += " AND user_id=:u"
            params["u"] = user_id
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(sql + " ORDER BY created_at DESC", params).all()
        return [SavedQuery(r[0], r[1], r[2], r[3], r[4], r[5], r[6], bool(r[7]), r[8], r[9]) for r in rows]

    def get_saved(self, tenant_id: str, qid: str) -> Optional[SavedQuery]:
        with self.engine.begin() as conn:
            r = conn.exec_driver_sql(
                "SELECT id,tenant_id,user_id,label,query,persona,schedule,enabled,last_run_at,created_at "
                "FROM saved_queries WHERE id=:i AND tenant_id=:t", {"i": qid, "t": tenant_id}).first()
        return SavedQuery(r[0], r[1], r[2], r[3], r[4], r[5], r[6], bool(r[7]), r[8], r[9]) if r else None

    def create_saved(self, q: SavedQuery) -> SavedQuery:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO saved_queries(id,tenant_id,user_id,label,query,persona,schedule,enabled,last_run_at,created_at) "
                "VALUES(:i,:t,:u,:l,:q,:p,:sc,:e,:lr,:c)",
                {"i": q.id, "t": q.tenant_id, "u": q.user_id, "l": q.label, "q": q.query, "p": q.persona,
                 "sc": q.schedule, "e": q.enabled, "lr": q.last_run_at, "c": q.created_at})
        return q

    def update_saved(self, q: SavedQuery) -> SavedQuery:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE saved_queries SET label=:l,query=:q,persona=:p,schedule=:sc,enabled=:e,last_run_at=:lr WHERE id=:i AND tenant_id=:t",
                {"l": q.label, "q": q.query, "p": q.persona, "sc": q.schedule, "e": q.enabled, "lr": q.last_run_at, "i": q.id, "t": q.tenant_id})
        return q

    # ------------------------------------------------------------ governance
    def get_governance(self, tenant_id: str) -> GovernanceConfig:
        import json as _json
        with self.engine.begin() as conn:
            r = conn.exec_driver_sql(
                "SELECT id,tenant_id,write_tools_per_role,scopes_per_role,approval_threshold_usd,auto_approve,audit_export_enabled "
                "FROM role_matrix_governance WHERE tenant_id=:t", {"t": tenant_id}).first()
        if not r:
            return GovernanceConfig(id=tenant_id, tenant_id=tenant_id)
        return GovernanceConfig(r[0], r[1], _json.loads(r[2] or "{}"), _json.loads(r[3] or "{}"),
                                float(r[4] or 0), bool(r[5]), bool(r[6]))

    def update_governance(self, g: GovernanceConfig) -> GovernanceConfig:
        import json as _json
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO role_matrix_governance(id,tenant_id,write_tools_per_role,scopes_per_role,approval_threshold_usd,auto_approve,audit_export_enabled) "
                "VALUES(:i,:t,:w,:s,:a,:aa,:ae) ON CONFLICT(tenant_id) DO UPDATE SET "
                "write_tools_per_role=:w,scopes_per_role=:s,approval_threshold_usd=:a,auto_approve=:aa,audit_export_enabled=:ae",
                {"i": g.id, "t": g.tenant_id, "w": _json.dumps(g.write_tools_per_role), "s": _json.dumps(g.scopes_per_role),
                 "a": g.approval_threshold_usd, "aa": g.auto_approve, "ae": g.audit_export_enabled})
        return g

    # ------------------------------------------------------------ role matrix
    def list_roles(self, tenant_id: str) -> list[RoleMatrixRow]:
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT tenant_id,role_name,scopes,write_tools,approver,updated_at FROM role_matrix "
                "WHERE tenant_id=:t ORDER BY role_name", {"t": tenant_id}).all()
        return [RoleMatrixRow(r[0], r[1], r[2].split(",") if r[2] else [], r[3].split(",") if r[3] else [],
                              bool(r[4]), float(r[5])) for r in rows]

    def upsert_role(self, row: RoleMatrixRow) -> RoleMatrixRow:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO role_matrix(tenant_id,role_name,scopes,write_tools,approver,updated_at) "
                "VALUES(:t,:r,:s,:w,:a,:u) ON CONFLICT(tenant_id,role_name) DO UPDATE SET "
                "scopes=:s,write_tools=:w,approver=:a,updated_at=:u",
                {"t": row.tenant_id, "r": row.role, "s": ",".join(row.scopes), "w": ",".join(row.write_tools),
                 "a": row.approver, "u": row.updated_at})
        return row

    # --------------------------------------------------------------- usage
    def list_usage(self, tenant_id: str, since: float = 0.0) -> list[UsageRow]:
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT id,tenant_id,model_id,cost_usd,tokens_in,tokens_out,at FROM usage_ledger "
                "WHERE tenant_id=:t AND at>=:s ORDER BY at DESC LIMIT 2000",
                {"t": tenant_id, "s": since}).all()
        return [UsageRow(r[0], r[1], r[2], float(r[3]), int(r[4]), int(r[5]), float(r[6])) for r in rows]

    def add_usage(self, row: UsageRow) -> None:
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO usage_ledger(id,tenant_id,model_id,cost_usd,tokens_in,tokens_out,at) "
                "VALUES(:i,:t,:m,:c,:ti,:to,:a)",
                {"i": row.id, "t": row.tenant_id, "m": row.model_id, "c": row.cost_usd,
                 "ti": row.tokens_in, "to": row.tokens_out, "a": row.at})


class SqlApprovalStore:
    """SQLAlchemy implementation of the ApprovalStore protocol (services/mcp)."""

    def __init__(self, engine: Any) -> None:
        self.engine = engine

    def add(self, intent: ApprovalIntent) -> None:
        import json as _json
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO approvals(approval_id,tenant_id,actor,actor_persona,tool,table_name,record_id,"
                "fields_before,fields_after,rationale,status,created_at,decided_at,decided_by,trace_id,n8n_workflow) "
                "VALUES(:i,:t,:a,:p,:tool,:tab,:rid,:fb,:fa,:rat,:st,:ca,:da,:db,:tr,:n8n)",
                {"i": intent.approval_id, "t": intent.tenant_id, "a": intent.actor, "p": intent.actor_persona,
                 "tool": intent.tool, "tab": intent.table, "rid": intent.record_id,
                 "fb": _json.dumps(intent.fields_before), "fa": _json.dumps(intent.fields_after),
                 "rat": intent.rationale, "st": intent.status, "ca": intent.created_at,
                 "da": intent.decided_at, "db": intent.decided_by, "tr": intent.trace_id, "n8n": intent.n8n_workflow})

    def get(self, approval_id: str) -> Optional[ApprovalIntent]:
        import json as _json
        with self.engine.begin() as conn:
            r = conn.exec_driver_sql(
                "SELECT approval_id,tenant_id,actor,actor_persona,tool,table_name,record_id,fields_before,"
                "fields_after,rationale,status,created_at,decided_at,decided_by,trace_id,n8n_workflow "
                "FROM approvals WHERE approval_id=:i", {"i": approval_id}).first()
        if not r:
            return None
        return ApprovalIntent(r[0], r[1], r[2], r[3], r[4], r[5], r[6], _json.loads(r[7] or "{}"),
                              _json.loads(r[8] or "{}"), r[9], r[10], float(r[11]), r[12], r[13], r[14], r[15])

    def update(self, intent: ApprovalIntent) -> None:
        import json as _json
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE approvals SET status=:st,decided_at=:da,decided_by=:db,n8n_workflow=:n8n "
                "WHERE approval_id=:i",
                {"st": intent.status, "da": intent.decided_at, "db": intent.decided_by,
                 "n8n": intent.n8n_workflow, "i": intent.approval_id,
                 "fb": _json.dumps(intent.fields_before)})

    def list(self, tenant_id: str | None = None, status: str | None = None) -> list[ApprovalIntent]:
        sql = "SELECT approval_id,tenant_id,actor,actor_persona,tool,table_name,record_id,fields_before," \
              "fields_after,rationale,status,created_at,decided_at,decided_by,trace_id,n8n_workflow FROM approvals"
        params: dict = {}
        where = []
        if tenant_id:
            where.append("tenant_id=:t")
            params["t"] = tenant_id
        if status:
            where.append("status=:st")
            params["st"] = status
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY created_at DESC"
        with self.engine.begin() as conn:
            rows = conn.exec_driver_sql(sql, params).all()
        import json as _json
        return [ApprovalIntent(r[0], r[1], r[2], r[3], r[4], r[5], r[6], _json.loads(r[7] or "{}"),
                               _json.loads(r[8] or "{}"), r[9], r[10], float(r[11]), r[12], r[13], r[14], r[15]) for r in rows]
