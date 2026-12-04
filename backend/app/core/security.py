import hmac
from typing import Optional
from fastapi import Header, HTTPException

from app.core.config import settings


def require_api_key(x_api_key: Optional[str] = Header(None, alias="X-API-Key")) -> None:
    """
    Shared-key check for the /api/v1 routes.

    This is a single shared secret, not user authentication: it keeps anonymous
    callers out but does not identify who is calling. With PISTA_API_KEY unset the
    API is open, which is only appropriate for local development.
    """
    expected = settings.PISTA_API_KEY
    if not expected:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")
