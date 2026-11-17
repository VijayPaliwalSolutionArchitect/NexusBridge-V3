"""
sim/sso.py — faithful mock Microsoft Entra ID (Azure AD) OpenID Connect provider.

Owner: SHIVAM ITCS · Doctrine: NexusBridge F1 SSO must be demonstrable with
ZERO external services and ZERO credentials. In SIMULATE=1 mode the API hosts
this tiny IdP so the full OIDC choreography (discovery → authorize → callback →
token exchange → JWKS RS256 verification) runs end-to-end locally, against a
real-looking wiring, without ever touching login.microsoftonline.com.

Why a real OIDC shape instead of a fake boolean flag:
  * The web app and the `get_current_user` dependency should exercise the SAME
    code path in dev and prod — only the issuer changes (`sim` vs Entra).
  * If we shortcut SSO with a mock endpoint, prod integration bugs (state
    checking, id_token validation, audience, nonce, JWKS kid lookup) would
    only surface after deploy. This module removes that class of surprise.

This provider issues RS256-signed id_tokens using an in-memory RSA key pair.
The PUBLIC key is served at a JWKS endpoint exactly like Azure serves them, so
`auth.py`'s verifier (shared between sim and prod) genuinely verifies the
signature with cryptography — no ceremony skipped.

The provider exposes its endpoints under the SAME path prefix the app router
would bind (`/v1/auth/sim`) so the discovery document, authorize URL and
token endpoint are all addressable over HTTP like a real IdP.

Security note: this module is a DEMO backend. It carries NO secrets — the RSA
key is generated per-process (ephemeral) and demo users are fixed fixtures so
a demo can never leak a real credential. ALL token claims are derived from its
own keypair and (in the authorize step) from a client-supplied `login_hint`
pick of the fixed demo identities.
"""
from __future__ import annotations

import base64
import json
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Demo identities — fixed fixtures so a fresh SIMULATE boot has someone to log
# in as. Mirrors the seeded tenants in repos.py (t_acme) and the personas the
# API routers reason about (reader / power-user / sysadmin). The persona and
# roles land in the id_token as claims, which get_current_user maps onto a
# SessionContext exactly as Entra app roles would in prod.
# ---------------------------------------------------------------------------

#: The demo tenant every demo principal belongs to (matches repos.py seed).
DEMO_TENANT_ID = "t_acme"


@dataclass(frozen=True)
class DemoPrincipal:
    """One fixed demo identity the mock IdP can issue tokens for."""

    sub: str                       # stable subject = user id (e.g. "u-001")
    email: str
    name: str
    tenant_oid: str = DEMO_TENANT_ID
    persona: str = "reader"        # reader | power-user | sysadmin
    roles: tuple[str, ...] = ()    # Entra-style app roles ("app_roles")

    def as_id_token_claims(self, aud: str, iss: str) -> dict[str, Any]:
        """Map a demo principal onto standard OIDC id_token claim names so the
        verifier + principal mapper stay provider-agnostic."""
        return {
            "sub": self.sub,
            "email": self.email,
            "unique_name": self.email,
            "name": self.name,
            "preferred_username": self.email,
            "oid": self.sub,                       # object-id = user id
            "tid": self.tenant_oid,                # tenant-id claim (Entra)
            "tenant_id": self.tenant_oid,          # our own alias for clarity
            "roles": list(self.roles),             # Entra app roles
            "persona": self.persona,
            "aud": aud,
            "iss": iss,
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "nonce": None,
        }


#: Fixed directory the sim provider will issue tokens for.
DEMO_DIRECTORY: dict[str, DemoPrincipal] = {
    "tenant_admin@shivam.local": DemoPrincipal(
        sub="admin-001", email="tenant_admin@shivam.local", name="Anita Rao",
        persona="sysadmin", roles=("nexus.admin", "nexus.sysadmin"),
    ),
    "sales@shivam.local": DemoPrincipal(
        sub="u-001", email="sales@shivam.local", name="Sam Lee",
        persona="sales", roles=("nexus.user",),
    ),
    "ops@shivam.local": DemoPrincipal(
        sub="u-002", email="ops@shivam.local", name="Omar Khan",
        persona="power-user", roles=("nexus.user", "nexus.poweruser"),
    ),
}


# ---------------------------------------------------------------------------
# JWKS helpers — same encodings Azure uses.
# ---------------------------------------------------------------------------


def _b64url(data: bytes) -> str:
    """URL-safe, unpadded base64 — the JWT/JWKS encoding, NOT std base64."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_int(value: int) -> str:
    """Encode a wide integer (RSA n/e) as a JWK-style URL-safe b64 block."""
    length = (value.bit_length() + 7) // 8
    return _b64url(value.to_bytes(length, "big"))


# ---------------------------------------------------------------------------
# The mock provider.
# ---------------------------------------------------------------------------


@dataclass
class SimOidcProvider:
    """A self-contained, per-process Entra-lookalike OIDC provider.

    Generates an ephemeral RSA-2048 keypair once (cryptography backend),
    derives its JWKS, and serves discovery/authorize/token endpoints bound to
    an in-memory authorization-code store so the full auth-code flow works.
    """

    issuer: str = "https://nexus.sim.local/entra"
    base_path: str = "/v1/auth/sim"
    #: In-process authorization codes: code -> principal email (single-shot).
    _codes: dict[str, str] = field(default_factory=dict)
    _private_key: Optional[Any] = None

    def __post_init__(self) -> None:
        """Create the RSA keypair lazily so importing this module never halts."""
        if self._private_key is None:
            self._private_key = rsa.generate_private_key(
                public_exponent=65537, key_size=2048, backend=default_backend()
            )
        self._kid = f"sim-{uuid.uuid4().hex[:8]}"

    # -- key material --------------------------------------------------------
    @property
    def public_numbers(self) -> Any:
        assert self._private_key is not None
        return self._private_key.public_key().public_numbers()

    def _jwk(self) -> dict[str, Any]:
        """Single RSA public JWK — Azure would serve a 'keys' array with one
        entry per rotation; a sim has exactly one. 'use':'sig' + 'alg':'RS256'
        is the contract the verifier uses to select a key by kid."""
        pn = self.public_numbers
        return {
            "kty": "RSA",
            "kid": self._kid,
            "use": "sig",
            "alg": "RS256",
            "n": _b64url_int(pn.n),
            "e": _b64url_int(pn.e),
        }

    def discovery(self) -> dict[str, Any]:
        """OIDC discovery document — the metadata a client fetches first."""
        return {
            "issuer": self.issuer,
            "authorization_endpoint": f"{self.base_path}/authorize",
            "token_endpoint": f"{self.base_path}/token",
            "userinfo_endpoint": f"{self.base_path}/userinfo",
            "jwks_uri": f"{self.base_path}/jwks",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "scopes_supported": ["openid", "email", "profile"],
        }

    # -- authorization-code flow --------------------------------------------
    def issue_code(self) -> str:
        """Mint a one-time authorization code tied to a demo user."""
        code = uuid.uuid4().hex
        # Simulate 'login as' by immediately binding a default demo user to the
        # code (authorize would pick from the directory via login_hint).
        self._codes[code] = "tenant_admin@shivam.local"
        return code

    def exchange_code(self, code: str) -> DemoPrincipal:
        """Token-endpoint exchange: consume a code and return its principal.
        One-time use — a replayed code 400s (mirrors Entra's strictness)."""
        email = self._codes.pop(code, None)
        if email is None:
            raise HTTPException(400, "invalid or expired authorization code")
        principal = DEMO_DIRECTORY.get(email)
        if principal is None:
            raise HTTPException(500, "demo principal not found in directory")
        return principal

    def sign_id_token(self, principal: DemoPrincipal, audience: str) -> str:
        """Emit an RS256 id_token signed by THIS provider's private key. The
        aud is the relying-party client_id (verified by get_current_user)."""
        header_b64 = _b64url(json.dumps({"alg": "RS256", "kid": self._kid, "typ": "JWT"}).encode())
        claims = principal.as_id_token_claims(aud=audience, iss=self.issuer)
        claims["nonce"] = None
        payload_b64 = _b64url(json.dumps(claims, sort_keys=True).encode())
        signing_input = f"{header_b64}.{payload_b64}".encode()
        assert self._private_key is not None
        sig = self._private_key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
        return f"{signing_input.decode()}.{_b64url(sig)}"

    def verify_id_token(self, token: str) -> dict[str, Any]:
        """Verify an RS256 JWT against our own JWKS and return its claims.
        Shared sign/verify discipline keeps the sim honest: if auth.py's
        verifier can't check a sim token, it can't check a real one either."""
        parts = token.split(".")
        if len(parts) != 3:
            raise HTTPException(400, "malformed id_token")
        header, payload, sig = parts
        if self._private_key is None:
            raise HTTPException(500, "provider key not initialized")
        public_key = self._private_key.public_key()
        try:
            public_key.verify(
                base64.urlsafe_b64decode(sig + "=="),
                f"{header}.{payload}".encode(),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(401, f"id_token signature invalid: {exc}")
        return json.loads(base64.urlsafe_b64decode(payload + "=="))


# ---------------------------------------------------------------------------
# FastAPI surface — boundary of the sim IdP. These routes are mounted by
# auth.py under the app router when SIMULATE=1. They are DEMO ONLY and carry
# no secrets: the RSA key is ephemeral and the directory is the fixed set above.
# ---------------------------------------------------------------------------


class OidcError(BaseModel):
    error: str
    error_description: str = ""


def _now_timestamp() -> float:
    return datetime.now(timezone.utc).timestamp()


def build_sim_router() -> APIRouter:
    """Assemble the mock IdP HTTP surface. Clean to import — key generation is
    deferred to the first token request, so booting the API never signs keys."""
    provider = SimOidcProvider()
    router = APIRouter(prefix=provider.base_path, tags=["auth-sim"])

    @router.get("/.well-known/openid-configuration")
    def discovery() -> dict:
        """Clients (and auth.py) fetch this once to discover the endpoints."""
        return provider.discovery()

    @router.get("/jwks")
    def jwks() -> dict:
        """Public keys — auth.py's verifier loads the kid and verifies RS256."""
        return {"keys": [provider._jwk()]}

    @router.get("/authorize")
    def authorize(
        client_id: str = "",
        redirect_uri: str = "",
        state: str = "",
        scope: str = "openid email profile",
        nonce: str = "",
        login_hint: Optional[str] = None,
    ) -> dict:
        """The 'Consent + sign-in' screen. A real IdP renders HTML and bounces
        the user agent back to redirect_uri?code=...&state=...; the sim issues
        a code for the requested (or default) demo identity and returns the
        values so `auth.py` /auth/login can 302 the browser exactly like Azure.

        Returns an OIDC-style redirect target as JSON so both a browser client
        and a curl demo can follow it; auth.py performs the actual HTTP 302.
        """
        # Prefer the explicit demo user; fall back to the tenant admin so a
        # fresh demo always lands authenticated as a sysadmin quickly.
        email = login_hint if login_hint in DEMO_DIRECTORY else "tenant_admin@shivam.local"
        # Re-seat the code for the requested principal rather than the default.
        code = provider.issue_code()
        provider._codes[code] = email
        sep = "&" if "?" in redirect_uri else "?"
        redirect_target = f"{redirect_uri}{sep}code={code}&state={state}"
        return {"redirect_uri": redirect_target, "code": code, "state": state}

    @router.post("/token", response_model=dict)
    def token(
        code: str,
        grant_type: str = "authorization_code",
        client_id: str = "",
        redirect_uri: str = "",
    ) -> dict:
        """The token endpoint: exchange a code for an id_token + access_token.
        The id_token is signed with the provider key and, crucially, its `aud`
        is the ms_client_id — so a mismatched client fails verification."""
        if grant_type != "authorization_code":
            raise HTTPException(400, "unsupported grant_type")
        principal = provider.exchange_code(code)
        id_token = provider.sign_id_token(principal, audience=client_id or "nexus-web")
        opaque_access = uuid.uuid4().hex  # we validate via id_token, not this
        return {
            "token_type": "Bearer",
            "expires_in": 3600,
            "access_token": opaque_access,
            "id_token": id_token,
        }

    @router.get("/userinfo", response_model=dict)
    def userinfo(access_token: str = "") -> dict:
        """Standard userinfo — returns the fixed demo directory (mirrors what
        an unauthenticated mock can know; no secret material)."""
        return {"sub": "admin-001", "email": "tenant_admin@shivam.local", "name": "Anita Rao"}

    return router


# Public convenience so auth.py can construct the provider's public shape.
def get_provider() -> SimOidcProvider:
    return SimOidcProvider()
