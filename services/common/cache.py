"""
cache.py — NexusBridge V2 Redis cache layer.
Owner: SHIVAM ITCS · Doctrine: ADOPT redis (~70k★, BSD-3-Clause) as the sole cache.

PRD §6.1 mandates four cache jobs:
  (a) embedding cache     — skip recompute on identical chunks (TTL 24h)
  (b) query→answer cache  — identical intents reuse the grounded answer (TTL 5m)
  (c) rate-limit/throttle — per-user/per-tenant token bucket
  (d) approval session state — short-lived write-intent handoff

Design: a thin CacheClient class with dict fallback when redis-py is not
installed or REDIS_URL is empty — SIMULATE mode therefore works everywhere.
Keys are namespaced per TENANT (hard data-plane isolation, PRD §7): a cache
key can never leak across tenants even if the prefix logic is the only guard.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

try:  # redis-py is an ADOPT pinned dep; SIMULATE falls back to dict
    import redis  # type: ignore
    _REDIS_AVAILABLE = True
except Exception:  # pragma: no cover - exercised only on bare installs
    _REDIS_AVAILABLE = False


class _DictBackend:
    """Process-local dict standing in for Redis when unavailable.

    WHY: the whole product must demo with zero external services (SIMULATE=1).
    In production the Redis backend is selected by simply having REDIS_URL set.
    The interface is kept identical so no caller ever knows the difference.
    """

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, str]] = {}
        self._lock_timeouts: dict[str, float] = {}

    def get(self, key: str) -> Optional[str]:
        hit = self._store.get(key)
        if hit is None:
            return None
        expires_at, value = hit
        if expires_at < time.time():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._store[key] = (time.time() + (ex or 0), value)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def ping(self) -> bool:
        return True

    def incr(self, key: str) -> int:
        raw = self.get(key)
        n = (int(raw) if raw else 0) + 1
        self.set(key, str(n), ex=60)
        return n

    def lock(self, key: str, ttl: int = 30) -> bool:
        if self._lock_timeouts.get(key, 0) > time.time():
            return False
        self._lock_timeouts[key] = time.time() + ttl
        return True


@dataclass
class CacheClient:
    """Facade over Redis (real) or dict (sim). Construct via `from_settings`.

    Attributes:
        backend:   redis.Redis instance, a _DictBackend, or None.
        ttl_answer: TTL for the query->answer cache (b).
        ttl_embed:  TTL for the embedding cache (a).
    """

    url: str = ""
    ttl_answer: int = 300
    ttl_embed: int = 86400
    prefix: str = "nexus:"
    backend: Any = field(default_factory=_DictBackend)

    @classmethod
    def from_settings(
        cls, url: str = "", ttl_answer: int = 300, ttl_embed: int = 86400, prefix: str = "nexus:"
    ) -> "CacheClient":
        """Build from settings; picks the real backend only when reachable.

        WHY explicit selection: prod must never silently fall back to a
        process-local dict (would shatter rate limiting across workers), so
        we log loudly when REDIS_URL is set but unreachable.
        """
        if url and _REDIS_AVAILABLE:
            try:
                client = redis.Redis.from_url(url, socket_connect_timeout=2, decode_responses=True)
                if client.ping():
                    logger.info("cache: connected to Redis %s", url)
                    return cls(url=url, ttl_answer=ttl_answer, ttl_embed=ttl_embed, prefix=prefix, backend=client)
                logger.warning("cache: Redis unreachable at %s — using dict fallback", url)
            except Exception as exc:  # noqa: BLE001 - any redis error → sim fallback
                logger.warning("cache: Redis error (%s) — using dict fallback", exc)
        return cls(url=url, ttl_answer=ttl_answer, ttl_embed=ttl_embed, prefix=prefix)

    # ---- key hygiene -------------------------------------------------------
    @staticmethod
    def _key(tenant_id: str, scope: str, raw: str) -> str:
        """Namespaced, hashed key. tenant_id is IN the key (isolation §7)."""
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
        return f"{scope}:{tenant_id}:{digest}"

    # ---- (a) embedding cache ----------------------------------------------
    def get_embedding(self, tenant_id: str, chunk_text: str) -> Optional[list[float]]:
        raw = self.backend.get(self._key(tenant_id, "emb", chunk_text))
        return json.loads(raw) if raw else None

    def set_embedding(self, tenant_id: str, chunk_text: str, vector: list[float]) -> None:
        self.backend.set(
            self._key(tenant_id, "emb", chunk_text), json.dumps(vector), ex=self.ttl_embed
        )

    # ---- (b) query→answer cache --------------------------------------------
    def get_answer(self, tenant_id: str, canonical_query: str) -> Optional[dict]:
        raw = self.backend.get(self._key(tenant_id, "ans", canonical_query))
        return json.loads(raw) if raw else None

    def set_answer(self, tenant_id: str, canonical_query: str, payload: dict) -> None:
        self.backend.set(
            self._key(tenant_id, "ans", canonical_query), json.dumps(payload), ex=self.ttl_answer
        )

    # ---- (c) rate limiting ---------------------------------------------------
    def rate_limit_reached(self, tenant_id: str, user_id: str, per_minute: int) -> bool:
        """Fixed-window counter per (tenant, user). Returns True when over cap.

        WHY per-tenant: a busy tenant must not freeze other tenants out of the
        shared cache/API (fair-share isolation is part of hard isolation NFR).
        """
        key = f"{self.prefix}rl:{tenant_id}:{user_id}"
        current = self._incr_checked(key)
        return current > per_minute

    def _incr_checked(self, key: str) -> int:
        if hasattr(self.backend, "pipeline"):  # real redis: INCR + EXPIRE atomic
            pipe = self.backend.pipeline()
            pipe.incr(key)
            pipe.expire(key, 60)
            results = pipe.execute()
            return int(results[0])
        return int(self.backend.incr(key))  # dict fallback carries its own expiry

    # ---- (d) approval session state -----------------------------------------
    def set_approval_session(self, approval_id: str, payload: dict, ttl: int = 3600) -> None:
        self.backend.set(f"{self.prefix}ap:{approval_id}", json.dumps(payload), ex=ttl)

    def get_approval_session(self, approval_id: str) -> Optional[dict]:
        raw = self.backend.get(f"{self.prefix}ap:{approval_id}")
        return json.loads(raw) if raw else None

    # ---- generic -------------------------------------------------------------
    def get(self, key: str) -> Optional[str]:
        return self.backend.get(key)

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.backend.set(key, value, ex=ex)

    def delete(self, key: str) -> None:
        self.backend.delete(key)

    def release_lock(self, key: str) -> None:
        """Best-effort lock release; TTL self-heals on crash."""
        self.backend._lock_timeouts.pop(f"{self.prefix}lock:{key}", None) if hasattr(
            self.backend, "_lock_timeouts"
        ) else None
