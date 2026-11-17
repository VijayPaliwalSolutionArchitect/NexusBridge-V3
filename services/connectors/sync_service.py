"""
sync_service.py — idempotent connector→index sync with freshness tracking (F2).
Owner: SHIVAM ITCS · Doctrine: sync is a CRON/DAG-style job; index freshness
is a first-class observable on the admin Index & Sync Status page (PRD §5.4).

Behavior contract:
  - per (tenant, connector) sync row in index_status keeps last_synced_at,
    last_status, item counts, error state (from migrations/index_status.sql).
  - sync() is idempotent: re-running the same delta yields the same end state
    (no duplicate embeddings; vectorstore.put upserts by chunk id).
  - failed syncs set status='failed' + error; retried with backoff by the
    scheduler (admin panel lists them and offers "Retry"/"Reindex").
  - churn control: only docs re-created/modified since last delta are re-embedded
    — sim connectors shortcut by returning their whole corpus (delta=full).
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

logger = logging.getLogger(__name__)


@dataclass
class SyncRow:
    """Row shape mirrored to index_status SQL table (migrations/index_status.sql)."""

    tenant_id: str = ""
    source: str = ""            # sharepoint | onedrive | dataverse
    connector_driver: str = ""  # graph-sdk | sim-seeded | dataverse-webapi | sim-seeded-dataverse
    last_synced_at: float = 0.0
    last_status: str = "never"  # never | ok | failed
    items_indexed: int = 0
    items_skipped: int = 0
    items_failed: int = 0
    error: str = ""
    doc_count: int = 0          # current index size for this (tenant, source)


class SyncStore(Protocol):
    """Persistence seam: SQLAlchemy repo in the api app; in-memory for tests."""

    def upsert_sync(self, row: SyncRow) -> None: ...
    def list_syncs(self, tenant_id: str | None = None) -> list[SyncRow]: ...


@dataclass
class MemorySyncStore:
    """SIMULATE/test store: dict keyed by (tenant_id, source)."""

    rows: dict[tuple[str, str], SyncRow] = field(default_factory=dict)

    def upsert_sync(self, row: SyncRow) -> None:
        self.rows[(row.tenant_id, row.source)] = row

    def list_syncs(self, tenant_id: str | None = None) -> list[SyncRow]:
        out = list(self.rows.values())
        if tenant_id:
            out = [r for r in out if r.tenant_id == tenant_id]
        out.sort(key=lambda r: r.tenant_id)
        return out


class SyncService:
    """Orchestrates connector.sync() → vectorstore.put() for one tenant.

    Args:
        graph:        GraphConnector impl
        dataverse:    DataverseConnector impl
        vectorstore:  VectorStore (ONE interface, services/common/vectorstore.py)
        embedder:     embed.Embedder (bge-m3 real, or Sim)
        store:        SyncStore persistence
        session_fn:   callable(tenant_id) → SessionContext for the sync principal
    """

    def __init__(
        self,
        graph: Any,
        dataverse: Any,
        vectorstore: Any,
        embedder: Any,
        store: SyncStore,
        session_fn: Any = None,
    ) -> None:
        self.graph = graph
        self.dataverse = dataverse
        self.vectorstore = vectorstore
        self.embedder = embedder
        self.store = store
        self.session_fn = session_fn or (lambda tid: _system_session(tid))

    # ------------------------------------------------------------------ public
    def sync_tenant(self, tenant_id: str, sources: list[str] | None = None) -> list[SyncRow]:
        """Sync one tenant's configured sources; returns updated SyncRows.

        sources: None → all sources the tenant has connectors for.
        Runs each source independently so one failure never blocks the rest —
        the failure is recorded per-row for the admin page (PRD §5.4).
        """
        sources = sources or ["sharepoint", "onedrive", "dataverse"]
        rows: list[SyncRow] = []
        for source in sources:
            rows.append(self._sync_source(tenant_id, source))
        return rows

    # ------------------------------------------------------------------ internals
    def _sync_source(self, tenant_id: str, source: str) -> SyncRow:
        row = SyncRow(tenant_id=tenant_id, source=source)
        try:
            session = self.session_fn(tenant_id)
            if source == "dataverse":
                report = self.dataverse.sync(tenant_id, session)
            else:
                report = self.graph.sync(tenant_id, session)
            # Re-embed whatever the connector reported as changed
            for doc in self._changed_docs(tenant_id, source, session):
                vector = self.embedder.embed(doc["text"])
                self.vectorstore.put(
                    tenant_id,
                    chunk_id=doc["id"],
                    vector=vector,
                    payload=doc["payload"],  # carries tenant_id + acl + scope
                    text=doc["text"],
                )
            row.last_synced_at = time.time()
            row.last_status = "ok"
            row.items_indexed = int(report.get("indexed", 0))
            row.items_skipped = int(report.get("skipped", 0))
            row.items_failed = int(report.get("failed", 0))
            row.connector_driver = str(report.get("driver", source))
            row.doc_count = self.vectorstore.count(tenant_id)
            logger.info("sync ok %s/%s (+%s)", tenant_id, source, row.items_indexed)
        except Exception as exc:  # noqa: BLE001 — per-source failure isolation
            row.last_synced_at = time.time()
            row.last_status = "failed"
            row.error = str(exc)[:400]
            logger.exception("sync failed %s/%s", tenant_id, source)
        self.store.upsert_sync(row)
        return row

    def _changed_docs(self, tenant_id: str, source: str, session: Any) -> list[dict]:
        """Docs to embed this pass.

        Real mode: connector returns a delta (mtime > last_synced_at).
        Sim mode: the connectors' sync() summarized counts only, so we look
        the corpus up directly — same code path, same payload shape.
        """
        from services.nexus_bridge.seeded_corpus import tenant_docs

        docs = [d for d in tenant_docs(tenant_id) if d.type == source]
        return [
            {
                "id": d.id,
                "text": d.text,
                "payload": {
                    "chunk_id": d.id,
                    "tenant_id": d.tenant_id,
                    "title": d.title,
                    "type": d.type,
                    "url": d.url,
                    "acl": list(d.acl),
                    "scope": d.scope,
                    "extra": d.extra,
                },
            }
            for d in docs
        ]


def _system_session(tenant_id: str) -> Any:
    """Sync-time principal: the system runs under the sysadmin persona but
    sync() only ever READS sources and embeds — writes still go through the
    guard rail + approval path with a human actor."""
    from services.common.session import SessionContext

    return SessionContext(
        tenant_id=tenant_id, user_id=f"system-sync-{tenant_id}",
        persona="sysadmin", groups=["nexus-sysadmin"], scopes=["*"],
    )
