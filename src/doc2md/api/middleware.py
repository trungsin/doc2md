"""Request-ID + uniform error-handler middleware.

Every request gets an `X-Request-ID` (preserved if the caller already set
one) so logs and JSON error bodies can be correlated. Uncaught exceptions
become 500 JSON responses instead of leaking tracebacks over the wire.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from doc2md.utils.errors import (
    Doc2MdError,
    EngineError,
    UnsupportedFormatError,
)
from doc2md.utils.logging import get_logger

logger = get_logger(__name__)

_REQUEST_ID_HEADER = "X-Request-ID"


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Inject a request id into `request.state` and the response headers."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get(_REQUEST_ID_HEADER) or uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[_REQUEST_ID_HEADER] = request_id
        return response


def install_error_handlers(app: FastAPI) -> None:
    """Map known error families to clean 4xx/5xx JSON responses."""

    @app.exception_handler(HTTPException)
    async def _http_exc(request: Request, exc: HTTPException) -> JSONResponse:
        # Re-emit FastAPI HTTPExceptions through `_error` so the body always
        # carries `request_id` — clients can't tell at runtime whether a 400
        # came from a route guard or a deeper Doc2MdError mapping.
        return _error(request, status=exc.status_code, detail=str(exc.detail))

    @app.exception_handler(UnsupportedFormatError)
    async def _unsupported(request: Request, exc: UnsupportedFormatError) -> JSONResponse:
        return _error(request, status=415, detail=str(exc))

    @app.exception_handler(EngineError)
    async def _engine_failed(request: Request, exc: EngineError) -> JSONResponse:
        return _error(request, status=422, detail=str(exc))

    @app.exception_handler(Doc2MdError)
    async def _generic_doc2md(request: Request, exc: Doc2MdError) -> JSONResponse:
        return _error(request, status=400, detail=str(exc))

    @app.exception_handler(FileNotFoundError)
    async def _file_missing(request: Request, exc: FileNotFoundError) -> JSONResponse:
        return _error(request, status=404, detail=f"file not found: {exc}")

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled error in request",
            extra={"request_id": getattr(request.state, "request_id", None)},
        )
        return _error(request, status=500, detail="internal server error")


def _error(request: Request, *, status: int, detail: str) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    response = JSONResponse(
        status_code=status,
        content={"detail": detail, "request_id": request_id},
    )
    if request_id is not None:
        response.headers[_REQUEST_ID_HEADER] = request_id
    return response
