"""Job poll + result download endpoints."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from doc2md.api.dependencies import get_job_store, require_api_key
from doc2md.api.job_store import JobStore
from doc2md.api.schemas import JobStatusResponse, OutputFormat

router = APIRouter()


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    tags=["jobs"],
    name="get_job",
    dependencies=[Depends(require_api_key)],
)
def get_job(job_id: str, store: Annotated[JobStore, Depends(get_job_store)]) -> JobStatusResponse:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="job not found")
    return JobStatusResponse(
        job_id=record.job_id,
        status=record.status,
        filename=record.filename,
        output_format=cast(OutputFormat, record.output_format),
        created_at=record.created_at,
        started_at=record.started_at,
        finished_at=record.finished_at,
        engine=record.engine,
        confidence=record.confidence,
        duration_ms=record.duration_ms,
        error=record.error,
    )


@router.get(
    "/jobs/{job_id}/result",
    tags=["jobs"],
    name="get_job_result",
    dependencies=[Depends(require_api_key)],
)
def get_job_result(job_id: str, store: Annotated[JobStore, Depends(get_job_store)]) -> FileResponse:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="job not found")
    if record.status == "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"job failed: {record.error or 'unknown error'}",
        )
    if record.status != "completed" or record.result_path is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"job not ready (status={record.status})",
        )
    if not record.result_path.exists():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="result expired or removed",
        )

    media_type = _media_type_for(record.output_format)
    return FileResponse(
        path=record.result_path,
        media_type=media_type,
        filename=record.result_path.name,
    )


def _media_type_for(output_format: str) -> str:
    if output_format == "md":
        return "text/markdown"
    if output_format == "json":
        return "application/json"
    return "application/zip"
