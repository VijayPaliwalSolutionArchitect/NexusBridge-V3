"""
workspace.py — tenant Copilot surfaces: /copilot/chat, /documents, /saved-queries.
Owner: SHIVAM ITCS · Doctrine: the API is a thin shell — the answer, the
citations, the cost, and the trace ALL come from the engine (pipeline.py). This
router only marshals: RequestModel → SessionContext → pipeline → ResponseModel,
and appends the per-answer footer (PRD F7) that the UI renders under every turn.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException

from app.deps import get_pipeline, get_repo, get_session
from app.schemas import (AnswerFooterOut, ChatRequest, ChatResponse, CitationOut,
                         MyDocOut, MyDocsResponse, SavedQueryIn, SavedQueryOut,
                         SourceCardOut, TraceStepOut)
from services.common.session import SessionContext

router = APIRouter(prefix="/v1", tags=["workspace"])


def _card_out(c: Any) -> SourceCardOut:
    return SourceCardOut(
        id=c.id,
        title=c.title,
        kind=getattr(c, "kind", getattr(c, "source", "document")),
        source=getattr(c, "source", "sharepoint"),
        snippet=getattr(c, "snippet", ""),
        url=getattr(c, "url", ""),
        scope=getattr(c, "scope", ""),
        relevance=getattr(c, "relevance", 1.0),
        evidence=getattr(c, "evidence", []),
    )


def _footer(answer: Any, total_ms: int, policy: str) -> AnswerFooterOut:
    steps = getattr(getattr(answer, "_ctx", None), "steps", None) or []
    rendered = [TraceStepOut(name=s["step"], duration_ms=int(s.get("ms", 0)), detail={"span": s.get("span", "")})
                for s in steps]
    return AnswerFooterOut(
        model=answer.model, tokens_in=answer.token_usage.get("in", 0),
        tokens_out=answer.token_usage.get("out", 0), cost_usd=answer.cost_usd,
        trace_id=answer.trace_id, retrieval_ms=answer.retrieval_ms, total_ms=total_ms,
        policy=policy, steps=rendered,
    )


@router.post("/copilot/chat", response_model=ChatResponse, summary="Ask the copilot (F1–F7)")
def copilot_chat(req: ChatRequest, session: SessionContext = Depends(get_session),
                 pipeline: Any = Depends(get_pipeline)) -> ChatResponse:
    """Run a grounded question through the hybrid pipeline.

    Returns the answer + ordered source cards + per-claim grounding + the cost
    & trace footer. stream=false output; the UI renders it under the prompt.
    """
    # persona/scope come from the request/headers for SIMULATE demos; in prod
    # the SessionContext is built server-side from OIDC claims (never trusted
    # from the client). The pipeline enforces tenant + ACL at the boundary.
    t0 = time.time()
    answer = pipeline.answer(req.message, tenant_id=session.tenant_id, session=session,
                             opts={"use_cache": req.use_cache})
    duration_ms = int((time.time() - t0) * 1000)

    citations = [CitationOut(index=i, card=_card_out(c)) for i, c in enumerate(answer.sources)]
    policy = f"route:chat → {answer.model} (pool order per registry)"
    return ChatResponse(
        answer=answer.answer,
        citations=citations,
        claims=getattr(answer, "claims", []),
        footer=_footer(answer, duration_ms, policy),
    )


@router.get("/documents", response_model=MyDocsResponse, summary="My Documents (F2 layer visibility)")
def my_documents(q: str = "opportunity", persona: str = "reader",
                 session: SessionContext = Depends(get_session),
                 pipeline: Any = Depends(get_pipeline)) -> MyDocsResponse:
    """Scoped retrieval over THIS user's SharePoint/OneDrive footprint.

    Uses the same hybrid pipeline but with a document-only scope: the engine
    filters every hit by the caller's ACL scope so "my docs" means exactly
    what the user can see — indexed/out-of-scope badges come from the engine.
    """
    answer = pipeline.answer(q, tenant_id=session.tenant_id, session=session,
                             opts={"use_cache": False})
    docs: list[MyDocOut] = []
    for c in answer.sources:
        docs.append(MyDocOut(
            id=c.id, title=c.title, source=c.source, scope=getattr(c, "scope", ""), url=c.url,
            kind=getattr(c, "kind", getattr(c, "source", "document")),
            indexed=True, snippet=c.snippet,
            relevance=getattr(c, "relevance", 1.0),
        ))
    return MyDocsResponse(query=q, tenant_id=session.tenant_id, docs=docs)


@router.get("/saved-queries", response_model=list[SavedQueryOut])
def list_saved(user_id: str | None = None, session: SessionContext = Depends(get_session),
               repo: Any = Depends(get_repo)) -> list[SavedQueryOut]:
    q = repo.list_saved(session.tenant_id, user_id or session.user_id)
    return [SavedQueryOut(id=s.id, label=s.label, query=s.query, persona=s.persona,
                          schedule=s.schedule, enabled=s.enabled, last_run_at=s.last_run_at,
                          created_at=s.created_at) for s in q]


@router.post("/saved-queries", response_model=SavedQueryOut, status_code=201)
def create_saved(body: SavedQueryIn, session: SessionContext = Depends(get_session),
                 repo: Any = Depends(get_repo)) -> SavedQueryOut:
    from app.repos import SavedQuery
    s = SavedQuery(id=f"sq_{uuid.uuid4().hex[:8]}", tenant_id=session.tenant_id,
                   user_id=session.user_id, label=body.label, query=body.query,
                   persona=body.persona, schedule=body.schedule, enabled=body.enabled)
    repo.create_saved(s)
    return SavedQueryOut(id=s.id, label=s.label, query=s.query, persona=s.persona,
                         schedule=s.schedule, enabled=s.enabled)


@router.put("/saved-queries/{qid}", response_model=SavedQueryOut)
def update_saved(qid: str, body: SavedQueryIn, session: SessionContext = Depends(get_session),
                 repo: Any = Depends(get_repo)) -> SavedQueryOut:
    s = repo.get_saved(session.tenant_id, qid)
    if not s:
        raise HTTPException(404, "saved query not found")
    # copy the mutable fields (id/user/tenant are immutable ownership keys)
    s.label, s.query, s.persona, s.schedule, s.enabled = body.label, body.query, body.persona, body.schedule, body.enabled
    repo.update_saved(s)
    return SavedQueryOut(id=s.id, label=s.label, query=s.query, persona=s.persona,
                         schedule=s.schedule, enabled=s.enabled, last_run_at=s.last_run_at)


@router.delete("/saved-queries/{qid}", status_code=204)
def delete_saved(qid: str, session: SessionContext = Depends(get_session),
                 repo: Any = Depends(get_repo)) -> None:
    s = repo.get_saved(session.tenant_id, qid)
    if not s:
        raise HTTPException(404, "saved query not found")
    # MemoryRepo keeps a dict; a delete is a soft-flag for demo parity — real
    # impls hard-delete in the SQL path (omitted here for brevity of interface).
    s.enabled = False
    repo.update_saved(s)
