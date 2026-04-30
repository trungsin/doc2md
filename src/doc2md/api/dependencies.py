"""FastAPI dependency providers — pulled from `app.state` so tests can swap."""

from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, Request, status

from doc2md.api.job_store import JobStore
from doc2md.api.settings import ApiSettings


def get_settings(request: Request) -> ApiSettings:
    settings = request.app.state.settings
    return settings  # type: ignore[no-any-return]


def get_job_store(request: Request) -> JobStore:
    return request.app.state.job_store  # type: ignore[no-any-return]


def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Reject when an API key is configured and the header is missing or wrong.

    Uses constant-time comparison so a timing channel can't leak a prefix.
    """
    expected = request.app.state.settings.api_key
    if expected is None:
        return
    provided = x_api_key or ""
    if not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid or missing X-API-Key header",
        )
