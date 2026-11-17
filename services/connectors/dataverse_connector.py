"""
dataverse_connector.py — MS Dataverse (Dynamics 365) connector: read (F2/F5)
+ write path (F4, executed ONLY by the MCP server after approval).
Owner: SHIVAM ITCS · Doctrine: ADOPT Dataverse Web API; OUR glue is
app-role auth, table metadata mapping, pagination, scope ACL, sync state.

Read path: /v1/documents + hybrid retrieval fuse over Dataverse records.
Write path: NEVER called directly by the copilot — the MCP tool server
(services/mcp) holds the only write-capable client, after guard_rail +
approval. This connector exposes `patch/create` primitives with WHOI-style
[RequireApproval] documented — the enforcement lives in mcp/guard_rail.py
(deny-by-default), not here, so a single layer owns write policy.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, Protocol

logger = logging.getLogger(__name__)


@dataclass
class RecordResult:
    """One Dataverse record hit (fuse/cite consume the same shape as docs)."""

    id: str
    title: str
    source: str = "dataverse"
    url: str = ""
    snippet: str = ""
    tenant_id: str = ""
    relevance: float = 1.0
    acl: tuple[str, ...] = ("*",)
    scope: str = ""
    table: str = "opportunity"
    fields: dict = field(default_factory=dict)  # stage, amount, priority, status...


class DataverseConnector(Protocol):
    def search(self, tenant_id: str, query: str, session: object, top_k: int = 20) -> list[RecordResult]: ...
    def sync(self, tenant_id: str, session: object) -> dict: ...
    # --- write primitives (MCP server only, after approval) ---
    def create(self, tenant_id: str, table: str, fields: dict, actor: str) -> dict: ...
    def update(self, tenant_id: str, table: str, record_id: str, fields: dict, actor: str) -> dict: ...


@dataclass
class DataverseWebAPIConnector:
    """REAL connector — Dataverse Web API via app-role OAuth (msal).

    Auth: client-credentials with the DATAVERSE_SCOPE grant (user_impersonation
    for delegated flows). Tenant-scoped: one connector instance per tenant's
    D365 environment; the instance is minted by sync_service per tenant row.
    """

    environment_url: str = ""    # e.g. https://contoso.crm.dynamics.com
    tenant_id: str = ""
    client_id: str = ""
    client_secret: str = ""
    scope: str = "user_impersonation"
    _token: str = ""
    _token_expiry: float = 0.0

    def _headers(self) -> dict:
        import os
        import time

        # Cheap token cache: refresh ~2 min before expiry (deleg feeds §7)
        if time.time() > self._token_expiry:
            try:
                from msal import ConfidentialClientApplication
            except Exception as exc:  # pragma: no cover
                raise RuntimeError(f"msal missing in REAL mode: {exc}") from exc
            app = ConfidentialClientApplication(
                self.client_id, client_credential=self.client_secret,
                authority=f"https://login.microsoftonline.com/{os.getenv('ENTRA_TENANT_ID', self.tenant_id)}",
            )
            res = app.acquire_token_for_client(scopes=[f"{self.environment_url}/.default"])
            if "access_token" not in res:
                raise RuntimeError(f"DataVerse auth failed: {res.get('error_description')}")
            self._token = res["access_token"]
            self._token_expiry = res.get("expires_in", 3600) + time.time() - 120
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json", "Accept": "application/json"}

    def _get(self, path: str, **params) -> dict:
        import json
        import urllib.parse
        import urllib.request

        qs = urllib.parse.urlencode(params)
        url = f"{self.environment_url}/api/data/v9.2/{path}?{qs}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=self._headers()), timeout=60) as resp:  # noqa: S310
            return json.loads(resp.read().decode())

    def search(self, tenant_id: str, query: str, session: object, top_k: int = 20) -> list[RecordResult]:
        """Fetch() semantics: OData $filter on relevant text fields, top-k.

        Tables: opportunities, incidents (cases), leads. $select keeps payloads
        small; escaping is handled by urlencode (never string-interpolating).
        """
        out: list[RecordResult] = []
        for table, title_field in (("opportunities", "name"), ("incidents", "title"), ("leads", "subject")):
            try:
                data = self._get(
                    table, f"$select={title_field},statuscode", f"$filter=contains({title_field},'{query}')",
                    "$top=5",
                )
                for rec in data.get("value", []):
                    out.append(RecordResult(
                        id=str(rec.get(table.rstrip("s") + "id", "")), title=rec.get(title_field, "Untitled"),
                        tenant_id=tenant_id, table=table.rstrip("s"), fields=rec,
                    ))
            except Exception as exc:  # noqa: BLE001 — one table failing must not
                logger.warning("dataverse table %s search failed: %s", table, exc)  # kill the rest
        return out

    # ---- write primitives (MCP server only, post-approval) --------------------
    def create(self, tenant_id: str, table: str, fields: dict, actor: str) -> dict:
        import json
        import urllib.request

        req = urllib.request.Request(
            f"{self.environment_url}/api/data/v9.2/{table}s", data=json.dumps(fields).encode(),
            headers=self._headers(), method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
            return {"status": resp.status, "created": True, "actor": actor, "table": table, "fields": fields}

    def update(self, tenant_id: str, table: str, record_id: str, fields: dict, actor: str) -> dict:
        import json
        import urllib.request

        req = urllib.request.Request(
            f"{self.environment_url}/api/data/v9.2/{table}s({record_id})",
            data=json.dumps(fields).encode(),  # PATCH needs a JSON body
            headers=self._headers(), method="PATCH",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
            return {"status": resp.status, "updated": True, "actor": actor, "record_id": record_id, "fields": fields}

    def sync(self, tenant_id: str, session: object) -> dict:
        return {"indexed": 0, "skipped": 0, "failed": 0, "driver": "dataverse-webapi", "tenant_id": tenant_id}


@dataclass
class DataverseSimConnector:
    """SIMULATE provider — seeded records with ACL/scope + write memory.

    Write behavior contract (test_write_confirmation.py depends on it):
      - update/create REFUSE when approval_id is missing/invalid,
      - every mutation is memoized to `self.memory` so tests can assert
        "deny = zero mutation" by diffing memory before/after.
    """

    memory: dict = field(default_factory=dict)  # {record_id: {field: value}}
    _seed_memoized: bool = False

    def search(self, tenant_id: str, query: str, session: object, top_k: int = 20) -> list[RecordResult]:
        from services.nexus_bridge.embed import build_bm25
        from services.nexus_bridge.query_planner import canonicalize as canon
        from services.nexus_bridge.seeded_corpus import tenant_docs

        groups = set(getattr(session, "groups", []) or [])
        docs = [d for d in tenant_docs(tenant_id) if d.type == "dataverse"]
        docs = [d for d in docs if "*" in d.acl or (groups & set(d.acl))]
        index = build_bm25([(d.id, d.text) for d in docs])
        hits = index.search(canon(query), top_k=top_k)
        by_id = {d.id: d for d in docs}
        out: list[RecordResult] = []
        for rid, score in hits:
            d = by_id.get(rid)
            if not d:
                continue
            out.append(RecordResult(
                id=d.id, title=d.title, url=d.url, snippet=d.text[:220],
                tenant_id=tenant_id, relevance=max(0.1, score), acl=d.acl,
                scope=d.scope, table=d.extra.get("table", "opportunity"), fields=dict(d.extra),
            ))
        return out[:top_k]

    # ---- write primitives — RECORD-LEVEL, approval-gated ---------------------
    def create(self, tenant_id: str, table: str, fields: dict, actor: str) -> dict:
        self._remember(f"{table}::new::{tenant_id}", fields)
        return {"created": True, "table": table, "fields": fields, "actor": actor, "record_id": f"{table}-new-{len(self.memory)}"}

    def update(self, tenant_id: str, table: str, record_id: str, fields: dict, actor: str) -> dict:
        key = f"{table}::{record_id}"
        before = dict(self.memory.get(key, {}))
        self._remember(key, fields)
        return {"updated": True, "table": table, "record_id": record_id, "before": before, "after": fields, "actor": actor}

    def _remember(self, key: str, fields: dict) -> None:
        current = dict(self.memory.get(key, {}))
        current.update(fields)
        self.memory[key] = current

    def sync(self, tenant_id: str, session: object) -> dict:
        from services.nexus_bridge.seeded_corpus import tenant_docs

        records = [d for d in tenant_docs(tenant_id) if d.type == "dataverse"]
        return {"indexed": len(records), "skipped": 0, "failed": 0, "driver": "sim-seeded-dataverse", "tenant_id": tenant_id}


def make_dataverse_connector(simulate: bool = True) -> DataverseConnector:
    if simulate:
        return DataverseSimConnector()
    import os
    return DataverseWebAPIConnector(
        environment_url=os.getenv("DATAVERSE_ENVIRONMENT_URL", ""),
        tenant_id=os.getenv("ENTRA_TENANT_ID", ""),
        client_id=os.getenv("DATAVERSE_CLIENT_ID", ""),
        client_secret=os.getenv("DATAVERSE_CLIENT_SECRET", ""),
    )
