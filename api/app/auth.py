"""Supabase JWT verification.

Supabase signs access tokens with ES256 (asymmetric, published in the project's
JWKS). We verify against that JWKS, with a legacy HS256 fallback for the JWT
secret. Secrets stay server-side.
"""

from __future__ import annotations

from typing import Dict, Optional

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings

bearer = HTTPBearer(auto_error=False)


def _jwks_url() -> str:
    return settings.supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"


def _decode(token: str) -> Optional[Dict]:
    # 1. Asymmetric (ES256/RS256) via the project JWKS.
    try:
        client = jwt.PyJWKClient(_jwks_url())
        signing_key = client.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
        )
    except Exception:
        pass

    # 2. Legacy HS256 with the configured JWT secret.
    try:
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
    except Exception:
        return None


def get_current_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> Dict:
    if creds is None:
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    payload = _decode(creds.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    return {"id": payload["sub"], "email": payload.get("email", "")}
