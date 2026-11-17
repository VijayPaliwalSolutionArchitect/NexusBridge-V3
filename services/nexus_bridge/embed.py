"""
embed.py — embedding adapter: ADOPT bge-m3 (BAAI, MIT) + BM25 keyword leg.
Owner: SHIVAM ITCS · Doctrine: never rebuild a golden model; the interface is
OURS, the model weights are theirs (PRD §9: "chunking + MTE(>1k) index strategy"
is our glue on top of bge-m3).

Pipeline role (PRD §6.1):  query → embed (bge-m3) + keyword (BM25) → ...
Two legs feed the retriever:
  - semantic: dense vector (bge-m3, 1024d multilingual — search in any language)
  - lexical:  BM25 tokens (built locally — no server needed; Qdrant ships a
              BM25 sidecar for heavy fleets, MASTER-REUSE-MAP §1)

SIMULATE: deterministic hashed vectors (same text → same vector) so tests and
demos never need the model weights (~2GB) or torch installed.
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from typing import Protocol

DIM = 1024  # bge-m3 output dims


# ---------------------------------------------------------------------------
# Semantic leg — bge-m3
# ---------------------------------------------------------------------------


class Embedder(Protocol):
    """What any embedding backend must provide. Callers code to THIS."""

    def embed(self, text: str) -> list[float]: ...

    def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


@dataclass
class BgeM3Embedder:
    """Real bge-m3 via sentence-transformers, loaded lazily (2GB model).

    WHY lazy: SIMULATE mode must boot in <1s with zero model downloads.
    Real deployments set EMBED_BACKEND=bge-m3 and the model downloads once.
    MTE (>1k token) chunks are handled by huggingface max_length=8192 — the
    PRD calls this part of our glue strategy.
    """

    model_name: str = "BAAI/bge-m3"
    _model: object = field(default=None, repr=False)

    def _load(self) -> None:
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # pinned optional dep

            self._model = SentenceTransformer(self.model_name, trust_remote_code=True)

    def embed(self, text: str) -> list[float]:
        self._load()
        vec = self._model.encode(text, normalize_embeddings=True)  # type: ignore[union-attr]
        return [float(x) for x in vec.tolist()]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        self._load()
        vecs = self._model.encode(texts, normalize_embeddings=True)  # type: ignore[union-attr]
        return [[float(x) for x in v.tolist()] for v in vecs]


@dataclass
class SimEmbedder:
    """Deterministic fake embeddings: same text → same 1024-d unit vector.

    WHY deterministic: citation grounding tests (PRD §10.2) and recall smoke
    (PRD §10.1) run in CI without model weights; semantic similarity degrades
    to lexical overlap of hashed n-grams, which is GOOD ENOUGH for the seeded
    corpus because golden queries share vocabulary with their gold docs.
    """

    dim: int = DIM

    def embed(self, text: str) -> list[float]:
        """Hash every 1-2 gram into a unit vector slot; L2-normalize."""
        vec = [0.0] * self.dim
        tokens = tokenize(text)
        grams = tokens + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for gram in grams:
            h = int(hashlib.blake2b(gram.encode("utf-8"), digest_size=4).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


def make_embedder(backend: str = "sim") -> Embedder:
    """Factory: 'sim' (default, deterministic) | 'bge-m3' (real weights)."""
    return BgeM3Embedder() if backend == "bge-m3" else SimEmbedder()


# ---------------------------------------------------------------------------
# Lexical leg — BM25 (our own small implementation, ~40 lines, zero deps)
# ---------------------------------------------------------------------------


def tokenize(text: str) -> list[str]:
    """Lowercase, drop punctuation, keep word stems prefixes (light Porter-lite)."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    # crude stem: strip common suffixes — enough for seeded corpus precision
    return [re.sub(r"(ing|ed|es|s)$", "", w) for w in words if len(w) > 2]


class BM25Index:
    """Okapi BM25 over a static corpus (query-time built for SIMULATE).

    Production swaps this for Postgres FTS or Qdrant's BM25 sidecar (ADOPT).
    We keep the full algorithm here — k1/b  tuned by retrieval evals (PRD §10).
    """

    def __init__(self, docs: list[tuple[str, str]], k1: float = 1.5, b: float = 0.75) -> None:
        """docs: list of (doc_id, text)."""
        self.k1, self.b = k1, b
        self.doc_ids: list[str] = [d[0] for d in docs]
        self.doc_lens: list[int] = []
        self.avgdl: float = 0.0
        self.df: dict[str, int] = {}
        self.tf: list[dict[str, int]] = []
        n = len(docs)
        total = 0
        for _, text in docs:
            toks = tokenize(text)
            self.doc_lens.append(len(toks))
            total += len(toks)
            term_map: dict[str, int] = {}
            for t in toks:
                term_map[t] = term_map.get(t, 0) + 1
            self.tf.append(term_map)
            for t in set(toks):
                self.df[t] = self.df.get(t, 0) + 1
        self.avgdl = total / n if n else 1.0
        self.n = n

    def score(self, query_terms: list[str], doc_idx: int) -> float:
        """Classic BM25: idf * (tf(k1+1)) / (tf + k1*(1 - b + b*dl/avgdl))."""
        dl = self.doc_lens[doc_idx]
        tf_map = self.tf[doc_idx]
        score = 0.0
        for term in query_terms:
            tf = tf_map.get(term, 0)
            if not tf:
                continue
            df = self.df.get(term, 0)
            # idf with smoothing to avoid negative values on common terms
            idf = math.log(1 + (self.n - df + 0.5) / (df + 0.5))
            denom = tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
            score += idf * (tf * (self.k1 + 1)) / denom
        return score

    def search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        """Ranked (doc_id, score) pairs for a query."""
        terms = tokenize(query)
        if not terms:
            return []
        scored = [(self.doc_ids[i], self.score(terms, i)) for i in range(self.n)]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [s for s in scored if s[1] > 0][:top_k]


def build_bm25(docs: list[tuple[str, str]]) -> BM25Index:
    """Convenience: build an index from (id, text) pairs."""
    return BM25Index(docs)
