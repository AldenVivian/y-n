"""Supabase JWT verification via JWKS (asymmetric keys).

Protected routes depend on `get_current_user_id`. The Celery worker does NOT use this;
it writes with the Supabase service role and bypasses RLS.
"""

from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import settings

# auto_error=False so we can apply the dev bypass when no token is present.
_bearer = HTTPBearer(auto_error=False)
_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        if not settings.supabase_jwks_url:
            raise RuntimeError("SUPABASE_JWKS_URL is not configured")
        _jwks_client = PyJWKClient(settings.supabase_jwks_url, cache_keys=True)
    return _jwks_client


async def get_current_user_id(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """Validate the bearer token and return the Supabase user id (`sub`).

    In dev (APP_ENV=dev) with DEV_USER_ID set, requests without a token resolve to that user.
    """
    if creds is None:
        if settings.is_dev and settings.dev_user_id:
            return settings.dev_user_id
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token")

    token = creds.credentials
    try:
        signing_key = _get_jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
            options={"verify_aud": True, "verify_exp": True},
        )
    except Exception as exc:  # noqa: BLE001 — any failure is a 401
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid or expired token"
        ) from exc

    sub = claims.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="token missing subject"
        )
    return str(sub)
