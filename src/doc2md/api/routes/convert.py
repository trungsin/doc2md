"""Convert endpoints — sync (small files inline) and async (jobs)."""

from __future__ import annotations

import asyncio
import shutil
import time
from typing import Annotated, cast

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)

from doc2md.api.conversion_service import (
    UploadTooLargeError,
    execute_async_job,
    prepare_async_job,
    primary_output_path,
    run_convert,
    save_upload,
)
from doc2md.api.dependencies import get_job_store, get_settings, require_api_key
from doc2md.api.job_store import JobStore
from doc2md.api.schemas import JobCreatedResponse, SyncConvertResponse
from doc2md.api.settings import ApiSettings
from doc2md.api_lib import OutputFormat
from doc2md.utils.errors import Doc2MdError

router = APIRouter()

_VALID_FORMATS = frozenset({"md", "bundle", "json"})


@router.post(
    "/convert",
    response_model=SyncConvertResponse,
    tags=["convert"],
    dependencies=[Depends(require_api_key)],
)
async def sync_convert(
    file: Annotated[UploadFile, File(description="Document to convert.")],
    settings: Annotated[ApiSettings, Depends(get_settings)],
    output_format: Annotated[str, Form()] = "md",
) -> SyncConvertResponse:
    """Synchronous conversion for small files (< `max_sync_upload_bytes`).

    Returns the markdown body inline when `output_format=md`. For `bundle`
    or `json`, callers should use `/convert/async` to get a downloadable
    artifact (sync would have to base64 the bundle which defeats the point).

    Conversion runs in a worker thread under `settings.sync_timeout_seconds`;
    a hostile or pathological input cannot pin the event loop.
    """
    fmt = _validate_format(output_format)
    if fmt != "md":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="sync endpoint supports output_format=md only; use /convert/async for bundle/json",
        )
    try:
        upload_path = save_upload(
            file,
            workdir=settings.workdir,
            max_bytes=settings.max_sync_upload_bytes,
        )
    except UploadTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc

    output_dir = upload_path.parent / "out"
    started = time.perf_counter()
    try:
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    run_convert,
                    upload_path,
                    settings=settings,
                    output_format=fmt,
                    output_dir=output_dir,
                ),
                timeout=settings.sync_timeout_seconds,
            )
        except TimeoutError as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=(
                    f"conversion exceeded {settings.sync_timeout_seconds}s; "
                    "retry via /convert/async"
                ),
            ) from exc

        duration_ms = (time.perf_counter() - started) * 1000
        md_path = primary_output_path(result, fmt)
        markdown = md_path.read_text(encoding="utf-8")
    finally:
        # Sync responses are inline; the upload + output tree have no further
        # use, so clean up immediately to avoid disk growth on every request.
        shutil.rmtree(upload_path.parent, ignore_errors=True)

    return SyncConvertResponse(
        filename=upload_path.name,
        output_format=fmt,
        engine=result.engine_used,
        confidence=result.confidence,
        duration_ms=duration_ms,
        markdown=markdown,
        detected_format=result.routing_decision.detected_format,
        fallback_chain=result.routing_decision.fallback_chain,
    )


@router.post(
    "/convert/async",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobCreatedResponse,
    tags=["convert"],
    dependencies=[Depends(require_api_key)],
)
def async_convert(
    request: Request,
    background: BackgroundTasks,
    file: Annotated[UploadFile, File(description="Document to convert.")],
    settings: Annotated[ApiSettings, Depends(get_settings)],
    store: Annotated[JobStore, Depends(get_job_store)],
    output_format: Annotated[str, Form()] = "md",
) -> JobCreatedResponse:
    """Enqueue an async conversion job. Returns 202 + job_id immediately."""
    fmt = _validate_format(output_format)
    try:
        record = prepare_async_job(file, settings=settings, output_format=fmt, store=store)
    except UploadTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except Doc2MdError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    background.add_task(
        execute_async_job,
        record.job_id,
        store=store,
        settings=settings,
        output_format=fmt,
    )

    base = str(request.url_for("get_job", job_id=record.job_id))
    return JobCreatedResponse(
        job_id=record.job_id,
        status_url=base,
        result_url=f"{base}/result",
    )


def _validate_format(value: str) -> OutputFormat:
    if value not in _VALID_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"unknown output_format={value!r}; expected one of {sorted(_VALID_FORMATS)}",
        )
    return cast(OutputFormat, value)
