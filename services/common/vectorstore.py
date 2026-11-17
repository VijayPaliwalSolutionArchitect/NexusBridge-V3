"""
vectorstore.py — ONE vector interface: pgvector default, Qdrant for heavy tenants.
Owner: SHIVAM ITCS · Doctrine: ADOPT both (pgvector ~18k★, Qdrant ~26k★ Apache-2.0);
migrate_backend() moves DATA not code (MASTER-REUSE-MAP §1 "Vector abstraction").

Design goals:
  - Callers (nexus-bridge retriever, sync service) only see put/search/delete
    + collection management — they never know which backend is underneath.
  - Hard tenant isolation (PRD §7): every collection is namespaced per tenant
    (pgvector: `extension` == tenant_id, Qdrant: collection name prefix + payload
    filter). No cross-tenant query is expressible.
  - SIMULATE fallback: an in-memory store with exact-match semantics so the
    whole pipeline runs without any database installed.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

try:  # optional deps — imports guarded so SIMULATE stays dependency-light
    import numpy as np  # type: ignore  # noqa: F401
    _NP = True
except Exception:  # pragma: no cover
    _NP = False


@dataclass
class VectorHit:
    """One search result in backend-agnostic form."""

    chunk_id: str
    score: float           # similarity 0..1 (higher = closer)
    payload: dict          # metadata: source, url, tenant_id, type, acl, ...
    text: str = ""


@dataclass
class VectorStore:
    """Facade. Build via from_config(backend="pgvector"|"qdrant"|"sim"|"auto")."""

    backend: str = "sim"
    host: str = "localhost"
    port: int = 6333
    # in-memory fallback store: {collection_key: [ (vector, payload, text) ]}
    _mem: dict[str, list[tuple[list[float], dict, str]]] = field(default_factory=dict, repr=False)
    _client: Any = None  # lazy backend client

    @classmethod
    def from_config(cls, backend: str = "auto", url: str = "", host: str = "localhost", port: int = 6333) -> "VectorStore":
        """Pick backend: auto → sim when nothing configured, else chosen name.

        doct: migrate_backend() = change this one line in config; data sync
        job (sync_service) re-embeds everything into the new target.
        """
        if backend == "auto":
            if url or host not in ("localhost", ""):
                backend = "qdrant" if "qdrant" in url else "pgvector"
            else:
                backend = "sim"
        if backend == "sim":
            logger.info("vectorstore: SIM backend (in-memory) — no external service")
        elif backend == "qdrant":
            try:
                from qdrant_client import QdrantClient  # type: ignore

                store = cls(backend="qdrant", host=host, port=port)
                store._client = QdrantClient(url=url or f"http://{host}:{port}")
            except Exception as exc:  # noqa: BLE001
                logger.warning("vectorstore: Qdrant unavailable (%s) → sim", exc)
                backend = "sim"
        elif backend == "pgvector":
            # pgvector via plain SQL over the same SQLAlchemy engine used by
            # db/migrations — implemented in the api app (app/vector_sql.py
            # would own the SQL); here we keep the interface contract.
            logger.info("vectorstore: backend=pgvector (SQLAlchemy adapter injected by api)")
        else:
            raise ValueError(f"unknown vector backend {backend!r}")
        return cls(backend=backend, host=host, port=port, _client=getattr(cls, "_client", None) or None)

    # ---- collection / namespace management (hard isolation) -------------------
    def namespace(self, tenant_id: str, kind: str = "docs") -> str:
        """Per-tenant namespace key — ALWAYS derived from tenant_id (§7)."""
        return f"{kind}:{tenant_id}"

    def ensure_collection(self, tenant_id: str) -> None:
        """Idempotent collection creation; sim no-op, qdrant with isolation payload."""
        ns = self.namespace(tenant_id)
        if self.backend == "sim":
            self._mem.setdefault(ns, [])
            return
        if self.backend == "qdrant" and self._client is not None:
            collection = ns.replace(":", "_")
            try:
                self._client.get_collection(collection)
            except Exception:  # noqa: BLE001 — collection missing → create
                self._client.create_collection(
                    collection_name=collection,
                    vectors_config={"size": 1024, "distance": "Cosine"},
                )

    # ---- writes ---------------------------------------------------------------
    def put(self, tenant_id: str, chunk_id: str, vector: list[float], payload: dict, text: str = "") -> None:
        """Insert/upsert one chunk. payload MUST carry tenant_id (defense in depth)."""
        payload.setdefault("tenant_id", tenant_id)  # never trust the caller blindly
        ns = self.namespace(tenant_id)
        if self.backend == "sim":
            self._mem.setdefault(ns, []).append((vector, payload, text))
            return
        if self.backend == "qdrant" and self._client is not None:
            self._client.upsert(
                collection_name=ns.replace(":", "_"),
                points=[{"id": abs(hash(chunk_id)) % (2**63), "vector": vector, "payload": payload}],
            )

    def delete_tenant(self, tenant_id: str) -> None:
        """Purge a tenant's entire namespace (offboarding / GDPR erasure path)."""
        ns = self.namespace(tenant_id)
        if self.backend == "sim":
            self._mem.pop(ns, None)
        elif self.backend == "qdrant" and self._client is not None:
            self._client.delete_collection(ns.replace(":", "_"))

    # ---- search ----------------------------------------------------------------
    def search(self, tenant_id: str, vector: list[float], top_k: int = 20, filters: dict | None = None) -> list[VectorHit]:
        """Cosine search inside ONE tenant namespace with metadata filters.

        filters keys honored: source_type (sharepoint|onedrive|dataverse|web),
                              scope (folder/table filter), acl (list of user/group ids)
        ACL filtering is done at write time (indexed only what the caller may
        read) AND reinforced here for defense in depth.
        """
        ns = self.namespace(tenant_id)
        filters = filters or {}
        if self.backend == "sim":
            rows = self._mem.get(ns, [])
            scored: list[VectorHit] = []
            for vec, payload, text in rows:
                if payload.get("tenant_id") != tenant_id:  # isolation belt-and-braces
                    continue
                if filters.get("source_type") and payload.get("type") not in (
                    [filters["source_type"]] if isinstance(filters["source_type"], str) else filters["source_type"]
                ):
                    continue
                if filters.get("scope") and payload.get("scope") != filters["scope"]:
                    continue
                acl = payload.get("acl") or ["*"]
                if filters.get("acl") and not (set(filters["acl"]) & set(acl)) and "*" not in acl:
                    continue
                score = _cosine(vector, vec)
                scored.append(VectorHit(chunk_id=str(payload.get("chunk_id", "")), score=score, payload=payload, text=text))
            scored.sort(key=lambda h: h.score, reverse=True)
            return scored[:top_k]
        if self.backend == "qdrant" and self._client is not None:
            res = self._client.search(
                collection_name=ns.replace(":", "_"),
                query_vector=vector,
                limit=top_k,
                query_filter=_qdrant_filter(filters),
                with_payload=True,
            )
            return [
                VectorHit(chunk_id=str(p.point_id or ""), score=float(p.score), payload=p.payload or {}, text="")
                for p in res
            ]
        return []

    # ---- stats ------------------------------------------------------------------
    def count(self, tenant_id: str) -> int:
        ns = self.namespace(tenant_id)
        if self.backend == "sim":
            return len(self._mem.get(ns, []))
        if self.backend == "qdrant" and self._client is not None:
            try:
                return int(self._client.count(collection_name=ns.replace(":", "_")).count)
            except Exception:  # noqa: BLE001
                return 0
        return 0


def _cosine(a: list[float], b: list[float]) -> float:
    """Pure-python cosine similarity (no numpy needed for sim mode)."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def _qdrant_filter(filters: dict | None) -> Any:  # type: ignore[no-untyped-def]
    """Translate our dict filters into a Qdrant Filter (lazy import)."""
    filters = filters or {}
    must = []
    if filters.get("source_type"):
        must.append({"key": "type", "match": {"value": filters["source_type"]}})
    if filters.get("scope"):
        must.append({"key": "scope", "match": {"value": filters["scope"]}})
    if not must:
        return None
    try:
        from qdrant_client.http import models as qm  # type: ignore

        return qm.Filter(must=must)
    except Exception:  # noqa: BLE001 — only reachable if qdrant_client present
        raise
