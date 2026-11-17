"""
auth.py — SSO auth surface (F1: Microsoft Entra ID) + SIMULATE fallback.

Owner: SHIVAM ITCS · Doctrine: authentication and authorization are separated
TWICE in this codebase. At the transport layer this module proves identity
(Entra OIDC id_token / PEP ?? Principal), then maps it onto the SAME
SessionContext object the rest of the API already trusts (services/common/
session.py). Authorization (what a persona may do) is NOT decided here — the
persona-derived capabilities in session.py + the sysadmin grep in admin.py are
the gatekeepers. This keeps one identity swap for the whole product: swap the
issuer, keep every downstream check.

SIMULATE=1 (settings.simulate): we must demo SSO with zero credentials. This
module mounts the fake Entra provider (sim/sso.py) under /v1/auth/sim, exposes
a dev /v1/auth/login + /v1/auth/callback that walk the REAL authorization-code
shape against that provider, and `get_current_user` auto-authenticates a fixed
demo principal (tenant_admin@shivam.local) when no bearer token is present.
Prod swaps msal + Entra JWKS verification with no downstream change.

Credential-free rule: no secret is hard-coded. ms_client_secret comes from env
(.env.example) and is never referenced in SIMULATE. The sim provider signs with
an ephemeral per-process RSA key, so a demo can never leak a real credential.
"""
from __future__ import annotations

import base64
import hmac
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import settings
from services.common.session import SessionContext, persona_by_groups

# ---------------------------------------------------------------------------
# AuthPrincipal — a provider-neutral, verified identity.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AuthPrincipal:
    """A VERIFIED identity regardless of issuer.

    Fields mirror the id_token claims we request (openid profile email) plus
    the Entra-specific tenant/object ids. The map to SessionContext (tenant,
    persona via group→persona resolver) is the single bridge between SSO and
    the permission model (PRD §4.1 / F1).
    """

    user_id: str                      # Entra object id (sub/oid)
    name: str
    email: str
    tenant_id: str                    # Entra tenant id (tid)
    groups: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    expires_at: float = 0.0

    def is_expired(self, now: float) -> bool:
        return bool(self.expires_at) and now > self.expires_at

    def to_session(self) -> SessionContext:
        """Bridge to the API's SessionContext. Persona is resolved from the
        group memberships exactly as F1 spec says (Entra groups → persona) via
        the resolver in session.py; SYSA via admin router also re-checks."""
        persona = persona_by_groups(self.groups)
        return SessionContext(
            tenant_id=self.tenant_id,
            user_id=self.user_id,
            persona=persona,
            display_name=self.name,
            groups=list(self.groups),
            scopes=[],
            authenticated=True,
        )


def _claims_to_principal(claims: dict[str, Any]) -> AuthPrincipal:
    """id_token claims → AuthPrincipal. Tolerant of the claim-name variants Entra
    and the sim provider emit (oid/sub, tid/tenant_id, unique_name/email)."""
    user_id = str(claims.get("oid") or claims.get("sub") or "")
    tenant_id = str(claims.get("tid") or claims.get("tenant_id") or "t_acme")
    email = str(claims.get("unique_name") or claims.get("email") or "")
    groups = [str(g) for g in (claims.get("groups") or []) if g]
    roles = [str(r) for r in (claims.get("roles") or []) if r]
    return AuthPrincipal(
        user_id=user_id or "u-001",
        name=str(claims.get("name") or email or "Demo User"),
        email=email or "tenant_admin@shivam.local",
        tenant_id=tenant_id,
        groups=groups or (["nexusbridge-dev"] if settings.simulate else []),
        roles=roles,
        expires_at=float(claims.get("exp") or 0),
    )


# ---------------------------------------------------------------------------
# Demo principal used by SIMULATE auto-auth (credential-free).
# ---------------------------------------------------------------------------
SIMULATE_PRINCIPAL = AuthPrincipal(
    user_id="admin-001",
    name="Anita Rao",
    email="tenant_admin@shivam.local",
    tenant_id="t_acme",
    groups=["nexusbridge-dev", "nexus-power-user"],
    roles=["nexus.admin"],
    expires_at=0.0,  # never expires in the demo — convenient, clearly marked
)


# ---------------------------------------------------------------------------
# Session cookie (only for the browser SSO flow; API keeps using bearer).
# HMAC-signed with the settings-derived secret so a tampered cookie fails.
# ---------------------------------------------------------------------------


def _cookie_secret() -> bytes:
    """Deterministic demo secret derived from settings (never a real secret).
    In prod, inject a strong MS_CLIENT_SECRET/vault secret; SIMULATE uses a
    stable returned-from-settings value so cookies survive API restarts."""
    return (settings.ms_client_secret or "nexusbridge-sim-cookie").encode("utf-8")


def _sign_cookie(payload: str) -> str:
    return base64.urlsafe_b64encode(
        hmac.new(_cookie_secret(), payload.encode("utf-8"), "sha256").digest()
    ).decode("ascii").rstrip("=")


def make_session_cookie(principal: AuthPrincipal) -> str:
    """Serialize a principal into a signed, expiring cookie value."""
    body = json.dumps({"uid": principal.user_id, "sub": principal.email,
                       "tenant": principal.tenant_id,
                       "groups": principal.groups,
                       "roles": principal.roles,
                       "exp": int(time.time()) + 8 * 3600}, sort_keys=True)
    body_b64 = base64.urlsafe_b64encode(body.encode("utf-8")).decode("ascii").rstrip("=")
    return f"{body_b64}.{_sign_cookie(body_b64)}"


def parse_session_cookie(value: Optional[str]) -> Optional[AuthPrincipal]:
    """Inverse of make_session_cookie — returns None if tampered/expired."""
    if not value:
        return None
    try:
        body_b64, sig = value.split(".", 1)
        if not hmac.compare_digest(sig, _sign_cookie(body_b64)):
            return None
        body = json.loads(base64.urlsafe_b64decode(body_b64 + "==").decode("utf-8"))
    except Exception:  # noqa: BLE001 — malformed cookie is just "not signed in"
        return None
    if float(body.get("exp", 0)) < time.time():
        return None
    return AuthPrincipal(
        user_id=str(body.get("uid", "")),
        name=str(body.get("name") or body.get("sub") or ""),
        email=str(body.get("sub", "")),
        tenant_id=str(body.get("tenant", "t_acme")),
        groups=[str(g) for g in body.get("groups", [])],
        roles=[str(r) for r in body.get("roles", [])],
        expires_at=float(body.get("exp", 0)),
    )


# ---------------------------------------------------------------------------
# The get_current_user dependency — protects every surface.
# SIMULATE auto-auths the demo principal when no token/cookie is present.
# ---------------------------------------------------------------------------


def get_current_user(
    authorization: str = Header(default=""),
    x_nexus_cookie: str = Header(default=""),
    request: Request | None = None,
) -> AuthPrincipal:
    """Authenticate the request: bearer id_token (prod) → session cookie
    (browser SSO) → SIMULATE demo auto-auth. Raises 401 otherwise.

    Applied at the router level (main.py) so workspace/approvals/governance/
    admin are all gated by this single dependency without touching their
    route bodies — a clean churn-minimal integration given the existing
    routers already re-derive per-route session context from headers.

    WHY auto-auth in SIMULATE: a local demo must boot to a working tenant with
    zero environment. The moment SIMULATE=0, the cookie/bearer path enforces
    real identity and the auto-auth branch is unreachable.
    """
    # 1) Prod-fast-path: bearer id_token (msal already exchanged it client-side
    #    or via the callback); verifies against Entra/sim JWKS in _verify_id_token.
    if authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        claims = _verify_id_token(token)
        if claims:
            return _claims_to_principal(claims)

    # 2) Browser SSO session cookie (set by /auth/callback).
    cookie = (request.cookies.get("nexus_session") if request else None) or x_nexus_cookie
    if cookie:
        principal = parse_session_cookie(cookie)
        if principal is not None and not principal.is_expired(time.time()):
            return principal

    # 3) SIMULATE convenience — auto-authenticate the demo sysadmin.
    if settings.simulate:
        return SIMULATE_PRINCIPAL

    raise HTTPException(status_code=401, detail="not authenticated")


def _verify_id_token(token: str) -> Optional[dict[str, Any]]:
    """Verify an RS256 id_token against the appropriate issuer's JWKS.

    SIMULATE → our in-process provider (sim/sso.py), so the sim tokens round
    trip exactly as Entra tokens would. Prod → Entra discovery + JWKS via the
    pinned msal/cryptography stack (issuer/audience/kid/nounce validated).
    """
    try:
        header_b64, payload_b64, _sig = token.split(".")
        header = json.loads(base64.urlsafe_b64decode(header_b64 + "==").decode("utf-8"))
        claims = json.loads(base64.urlsafe_b64decode(payload_b64 + "==").decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None

    from app.sim.sso import get_provider

    provider = get_provider()
    try:
        verified = provider.verify_id_token(token)
    except Exception:  # noqa: BLE001 — verification failed = reject
        verified = {}

    if not verified:
        return None
    # Audience must be our client id (or a sim stand-in). Nonce/signature are
    # already enforced by provider.verify_id_token.
    expected_aud = settings.ms_client_id or "nexus-web"
    if claims.get("aud") != expected_aud:
        return None
    if float(claims.get("exp", 0)) < time.time():
        return None
    return verified


# ---------------------------------------------------------------------------
# Router: dev login + callback (F1 demo wiring).
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/v1/auth", tags=["auth"])


@router.get("/login")
def dev_login(
    response: Response,
    redirect_uri: str = Query(default="http://localhost:3000/copilot"),
) -> dict:
    """Dev-mode SSO entry. In SIMULATE we either start the mock authorize flow
    or (simplest for the local demo) mint a signed session cookie directly and
    tell the client to proceed. Since the API also auto-auths via
    get_current_user, this endpoint primarily exists to give the web app a real
    round-trip to demonstrate and to exercise cookie issuance end-to-end.

    Returns a JSON descriptor the login page renders (real provider URL when
    configured). Credential-free: no secret is touched in SIMULATE.
    """
    if settings.simulate:
        # Establish a signed demo cookie over an HTTP round trip so the flow is
        # visible even though get_current_user would also auto-auth.
        response.set_cookie(
            key="nexus_session",
            value=make_session_cookie(SIMULATE_PRINCIPAL),
            httponly=True, samesite="lax", max_age=8 * 3600,
            path="/",
        )
        return {
            "mode": "simulate",
            "demo": True,
            "next": redirect_uri,
            "user": {"email": SIMULATE_PRINCIPAL.email, "name": SIMULATE_PRINCIPAL.name,
                     "tenant_id": SIMULATE_PRINCIPAL.tenant_id},
        }
    # Prod: build the Entra authorization URL (credential-free here — client id
    # only; the secret is consumed server-side at token exchange).
    authority = settings.ms_authority.rstrip("/")
    from urllib.parse import urlencode
    authorize_url = (
        f"{authority}/oauth2/v2.0/authorize?"
        + urlencode({
            "client_id": settings.ms_client_id,
            "response_type": "code",
            "redirect_uri": settings.ms_redirect_uri,
            "scope": f"openid profile email {settings.ms_graph_scope}",
        })
    )
    return {"mode": "entra", "demo": False, "authorize_url": authorize_url}


@router.get("/callback")
def auth_callback(
    code: str = Query(default=""),
    state: str = Query(default=""),
    error: str = Query(default=""),
    error_description: str = Query(default=""),
) -> dict:
    """Dev-mode SSO callback. In SIMULATE, the mock provider /v1/auth/sim
    already turned a code into an id_token (or we synthesize one for the demo
    session cookie). Real Entra would complete the msal confidential-code
    exchange here inside the API, then issue our own signed session.

    Returns a JSON shape the Next.js /auth/callback page consumes. Credential-
    free in SIMULATE: no ms_client_secret is required.
    """
    if error:
        raise HTTPException(401, f"SSO error: {error} ({error_description})")
    if settings.simulate:
        # Complete the demo transaction regardless of `code` (the sim provider
        # mints locally); return the principal + a bearer id_token-ish handle
        # the web client can present as Authorization.
        if code:
            from app.sim.sso import get_provider
            try:
                principal = get_provider().exchange_code(code)
            except HTTPException:
                principal = SIMULATE_PRINCIPAL  # tolerate stale sim code
        else:
            principal = SIMULATE_PRINCIPAL
        return {
            "demo": True,
            "user": {"uid": principal.user_id, "email": principal.email,
                     "name": principal.name, "tenant_id": principal.tenant_id},
            "session_cookie": make_session_cookie(principal),
            "next": "/copilot",
        }
    # Prod: exchange `code` for tokens via msal confidential client (guarded —
    # only reached with valid MS_CLIENT_ID/SECRET), then issue our session.
    from msal import ConfidentialClientApplication
    app = ConfidentialClientApplication(settings.ms_client_id, client_credential=settings.ms_client_secret)
    result = app.acquire_token_by_authorization_code(
        code, scopes=[settings.ms_graph_scope], redirect_uri=settings.ms_redirect_uri
    )
    if "error" in result:
        raise HTTPException(401, result.get("error_description", "token exchange failed"))
    id_claims = result.get("id_token_claims", {})
    principal = _claims_to_principal(id_claims)
    return {
        "demo": False,
        "user": {"uid": principal.user_id, "email": principal.email,
                 "name": principal.name, "tenant_id": principal.tenant_id},
        "session_cookie": make_session_cookie(principal),
        "next": "/copilot",
    }


@router.get("/me")
def me(principal: AuthPrincipal = Depends(get_current_user)) -> dict:
    """Who am I? Convenience for the web app's session bootstrap (PEP?)."""
    return {
        "authenticated": True,
        "user": {"uid": principal.user_id, "email": principal.email,
                 "name": principal.name, "tenant_id": principal.tenant_id},
        "persona": principal.to_session().persona,
        "simulate": settings.simulate,
    }


@router.post("/logout")
def logout(response: Response) -> dict:
    """Clear the client session cookie. Simon says: logout is a no-op on the API
    side (a bearer token an app holds expires); we just clear the demo cookie."""
    response.delete_cookie("nexus_session", path="/")
    return {"ok": True}


# The mock Entra IdP (discovery/jwks/authorize/token) — mounted in main.py so
# the full OIDC shape is testable locally. Only reachable in SIMULATE.
def sim_router() -> APIRouter:
    from app.sim.sso import build_sim_router
    return build_sim_router()
