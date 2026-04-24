import logging
import time

import httpx
import jwt
from jwt import PyJWK
from fastapi import HTTPException, Request

from config import settings

logger = logging.getLogger(__name__)

_jwks_cache: dict[str, PyJWK] = {}
_jwks_last_fetch: float = 0
_JWKS_MIN_REFRESH = 10


async def _fetch_jwks() -> None:
    global _jwks_last_fetch
    url = f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, timeout=10)
        resp.raise_for_status()
    data = resp.json()
    _jwks_cache.clear()
    for key_data in data.get("keys", []):
        kid = key_data.get("kid")
        if kid:
            _jwks_cache[kid] = PyJWK(key_data)
    _jwks_last_fetch = time.monotonic()
    logger.info("Fetched %d JWKS keys from Supabase", len(_jwks_cache))


async def get_current_user(request: Request) -> str:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization header")

    token = auth_header.removeprefix("Bearer ").strip()

    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    kid = header.get("kid")
    alg = header.get("alg", "")

    # Try JWKS-based verification (cloud Supabase / ES256 / RS256)
    if kid:
        if kid not in _jwks_cache:
            if time.monotonic() - _jwks_last_fetch >= _JWKS_MIN_REFRESH:
                await _fetch_jwks()
        if kid in _jwks_cache:
            jwk = _jwks_cache[kid]
            try:
                payload = jwt.decode(
                    token,
                    jwk.key,
                    algorithms=["ES256", "RS256", "HS256"],
                    audience="authenticated",
                )
                user_id = payload.get("sub")
                if not user_id:
                    raise HTTPException(status_code=401, detail="Token missing sub claim")
                return user_id
            except jwt.InvalidTokenError as e:
                logger.warning("JWKS verification failed: %s", e)

    # Fall back to direct HS256 verification for local GoTrue
    if settings.SUPABASE_JWT_SECRET and alg == "HS256":
        try:
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(status_code=401, detail="Token missing sub claim")
            return user_id
        except jwt.InvalidTokenError as e:
            logger.warning("HS256 fallback failed (alg=%s, secret_set=%s): %s", alg, bool(settings.SUPABASE_JWT_SECRET), e)
    else:
        logger.warning("HS256 fallback skipped (alg=%s, secret_set=%s)", alg, bool(settings.SUPABASE_JWT_SECRET))

    raise HTTPException(status_code=401, detail="Invalid token")
