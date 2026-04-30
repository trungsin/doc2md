"""Health + readiness + engine listing endpoints.

`/health` is liveness — returns OK as long as the process is up.
`/ready` is readiness — returns OK only after engines are registered.
`/engines` lists registered engine adapters for client preflight.
"""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from doc2md import __version__
from doc2md.api.schemas import (
    EngineInfo,
    EngineListResponse,
    HealthResponse,
    ReadyResponse,
)
from doc2md.api_lib import ensure_default_engines_registered
from doc2md.engines.base import EngineAdapter, list_engines

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    return HealthResponse(version=__version__)


@router.get("/ready", response_model=ReadyResponse, tags=["health"])
def ready(response: Response) -> ReadyResponse:
    ensure_default_engines_registered()
    engines = [a.name for a in list_engines()]
    if not engines:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(status="not_ready", engines=[], detail="no engines registered")
    return ReadyResponse(status="ready", engines=engines)


@router.get("/engines", response_model=EngineListResponse, tags=["engines"])
def engines() -> EngineListResponse:
    ensure_default_engines_registered()
    return EngineListResponse(engines=[_to_info(a) for a in list_engines()])


def _to_info(adapter: EngineAdapter) -> EngineInfo:
    return EngineInfo(
        name=adapter.name,
        supported_formats=sorted(adapter.supported_formats),
        requires_gpu=bool(getattr(adapter, "requires_gpu", False)),
    )
