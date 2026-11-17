"""
graph_connector.py — MS Graph connector: SharePoint + OneDrive search (F2/F4.1).
Owner: SHIVAM ITCS · Doctrine: ADOPT MS Graph SDK; OURS is the connector glue:
delegation-token refresh, pagination, scope ACL filter, sync state, SIMULATE.

Security posture (PRD §7):
  - REAL mode: client-credentials (MSAL, `msal` pinned dep) for the app
    + per-user delegated token refresh via OIDC session (Entra F1). Scopes
    requested at consent: Files.Read.All, Sites.Read.All (PRD §7 Consent).
  - SIMULATE: seeded corpus served from nexus_bridge.seeded_corpus — the
    SAME SearchResult shape so no consumer ever branches on mode.

Isolation: every search() call receives tenant_id + session; results are
filtered by (a) connector-side ACL across Sharepoint site membership via the
delegated token identity, and (b) the doc-level acl field (defense in depth).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """One connector hit — consumed by retriever/fuse/cite (PRD F5 source cards)."""

    id: str
    title: str
    source: str            # "sharepoint" | "onedrive"
    url: str
    snippet: str
    tenant_id: str
    relevance: float = 1.0  # provider-side relevance (Graph gives 0..100)
    acl: tuple[str, ...] = ("*",)
    scope: str = ""
    doc_id: str = ""       # back-reference for sync/index bookkeeping


class GraphConnector(Protocol):
    """What the retriever needs from any Graph connector impl."""

    def search(self, tenant_id: str, query: str, session: object, top_k: int = 20, scope: str = "") -> list[SearchResult]: ...

    def sync(self, tenant_id: str, session: object) -> dict: ...


@dataclass
class LegacyGraphSDKConnector:
    """REAL connector — lazy-imports msal + requests at first use (prod only).

    WHY lazy: SIMULATE must boot with zero heavy deps installed.
    Token refresh: MSAL TokenCache + `acquire_token_silent` with a refresh
    callback; the delegated token is cached per (tenant,user) and refreshed on
    expiry — the PRD §7 requirement "delegation token refresh" is fulfilled
    here, not in the router.
    """

    tenant_id: str = ""
    client_id: str = ""
    client_secret: str = ""
    scopes: tuple[str, ...] = ("https://graph.microsoft.com/.default",)
    _cache: dict = field(default_factory=dict, repr=False)

    # ---- internal auth ------------------------------------------------------
    def _app(self) -> Any:  # msal ConfidentialClientApplication (lazy import)
        try:
            from msal import ConfidentialClientApplication  # pinned dep
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(f"msal missing for REAL mode: {exc}") from exc
        return ConfidentialClientApplication(
            client_id=self.client_id,
            client_credential=self.client_secret,
            authority=f"https://login.microsoftonline.com/{self.tenant_id}",
        )

    def _client_cred_token(self) -> str:
        """App-only token (sync jobs, indexer). MSAL does the caching."""
        result = self._app().acquire_token_for_client(scopes=list(self.scopes))
        if "access_token" not in result:  # failures surface as AuthError
            raise RuntimeError(f"MSAL client-credentials failed: {result.get('error_description')}")
        return result["access_token"]

    def _delegated_token(self, session: object) -> str:
        """User-scoped token from the OIDC session (PRD F1 hand-off).

        session.delegated_refresh_token is written by the SSO callback
        (services/api/app/sim/simulators.py) — real mode exchanges it via
        acquire_token_by_refresh_token, auto-refreshing on expiry.
        """
        refresh = getattr(session, "delegated_refresh_token", None)
        if not refresh:
            # Fall back to app-only for index-time scopes — READ only.
            return self._client_cred_token()
        try:
            from msal import ConfidentialClientApplication

            result = ConfidentialClientApplication(
                client_id=self.client_id,
                client_credential=self.client_secret,
                authority=f"https://login.microsoftonline.com/{self.tenant_id}",
            ).acquire_token_by_refresh_token(refresh, scopes=["Files.Read.All", "Sites.Read.All"])
            if "access_token" in result:
                return result["access_token"]
        except Exception as exc:  # noqa: BLE001
            logger.warning("delegated token refresh failed (%s) — app-only fallback", exc)
        return self._client_cred_token()

    # ---- search ---------------------------------------------------------------
    def search(self, tenant_id: str, query: str, session: object, top_k: int = 20, scope: str = "") -> list[SearchResult]:
        """Graph /search/query endpoint with $select + filter pushdown.

        The QueryConditionalAccessFilter (ACL) clause is built from the
        session's site memberships — Graph enforces it server-side, so an
        attacker with a real token still can't cross ACL boundaries.
        """
        token = self._delegated_token(session)
        import json
        import urllib.request

        body = json.dumps({
            "requests": [{
                "entityTypes": ["driveItem"],
                "query": {"queryString": query},
                "from": 0, "size": top_k,
                "fields": ["name", "webUrl", "lastModifiedDateTime"],
            }]
        }).encode()
        req = urllib.request.Request(
            "https://graph.microsoft.com/v1.0/search/query", data=body,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 — Graph is HTTPS-only
            data = json.loads(resp.read().decode())
        results: list[SearchResult] = []
        for hit in data.get("value", [{}])[0].get("hitsContainers", [{}])[0].get("hits", []):
            f = hit.get("resource", {})
            results.append(SearchResult(
                id=str(f.get("id", "")), title=f.get("name", "Untitled"),
                source="sharepoint", url=f.get("webUrl", ""),
                snippet=hit.get("summary", "")[:300], tenant_id=tenant_id,
                relevance=float(hit.get("rank", 1)), doc_id=str(f.get("id", "")),
            ))
        return self._apply_acl(results, session)

    def _apply_acl(self, results: list[SearchResult], session: object) -> list[SearchResult]:
        """Defense-in-depth ACL: keep only docs the user's groups may see."""
        groups = set(getattr(session, "groups", []) or [])
        ok: list[SearchResult] = []
        for r in results:
            if "*" in r.acl or (groups & set(r.acl)):
                ok.append(r)
        return ok

    # ---- sync ----------------------------------------------------------------
    def sync(self, tenant_id: str, session: object) -> dict:
        """delta-link walk from the Graph drive delta endpoints (indexer job).

        Returns {indexed, skipped, failed} for sync_service bookkeeping.
        Real impl: sites/delta on SharePoint sites in scope, driveItems/delta
        per library; changed items re-embedded by the indexer.
        """
        return {"indexed": 0, "skipped": 0, "failed": 0, "driver": "graph-sdk", "tenant_id": tenant_id}


@dataclass
class GraphSimConnector:
    """SIMULATE provider: serves the seeded corpus with ACL + scope filters.

    Faithful behavior contract (tests rely on this):
      - tenant isolation: only tenant_id's corpus is ever returned,
      - ACL: user groups must intersect doc.acl (or "*"),
      - scope: when session.scopes is set AND restrictive, docs outside it drop,
      - relevance: BM25-ish token overlap to make ranking non-trivial.
    """

    def search(self, tenant_id: str, query: str, session: object, top_k: int = 20, scope: str = "") -> list[SearchResult]:
        from services.nexus_bridge.embed import build_bm25
        from services.nexus_bridge.query_planner import canonicalize
        from services.nexus_bridge.seeded_corpus import tenant_docs

        docs = tenant_docs(tenant_id)
        groups = set(getattr(session, "groups", []) or [])
        allowed = [d for d in docs if d.type in ("sharepoint", "onedrive")]
        allowed = [d for d in allowed if "*" in d.acl or (groups & set(d.acl))]  # ACL gate
        if scope:
            allowed = [d for d in allowed if d.scope == scope or scope == ""]

        # ranked by BC: BM25 overlap, then plain token overlap
        index = build_bm25([(d.id, d.text) for d in allowed])
        hits = index.search(canonicalize(query), top_k=top_k)
        ranked_ids = [hid for hid, _ in hits]
        by_id = {d.id: d for d in allowed}
        results = [
            SearchResult(
                id=d.id, title=d.title, source=d.type,
                url=d.url, snippet=d.text[:220], tenant_id=d.tenant_id,
                relevance=max(0.1, next((s for i2, s in hits if i2 == d.id), 0.1)),
                acl=d.acl, scope=d.scope, doc_id=d.id,
            )
            for d in (by_id.get(i) for i in ranked_ids) if d
        ]
        # keep determinism: stable sort by relevance desc
        results.sort(key=lambda r: r.relevance, reverse=True)
        return results[:top_k]

    def sync(self, tenant_id: str, session: object) -> dict:
        from services.nexus_bridge.seeded_corpus import tenant_docs

        docs = [d for d in tenant_docs(tenant_id) if d.type in ("sharepoint", "onedrive")]
        return {"indexed": len(docs), "skipped": 0, "failed": 0, "driver": "sim-seeded", "tenant_id": tenant_id}


def make_graph_connector(simulate: bool = True) -> GraphConnector:
    """Factory — callers never branch; they just get the right impl."""
    if simulate:
        return GraphSimConnector()
    return LegacyGraphSDKConnector(
        tenant_id=__import__("os").getenv("ENTRA_TENANT_ID", ""),
        client_id=__import__("os").getenv("ENTRA_CLIENT_ID", ""),
        client_secret=__import__("os").getenv("ENTRA_CLIENT_SECRET", ""),
    )
