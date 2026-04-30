"""Pydantic request/response models for the REST API.

Kept thin — most types are re-derived from `api_lib.ConvertResult`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

JobStatus = Literal["pending", "running", "completed", "failed"]
OutputFormat = Literal["md", "bundle", "json"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str


class ReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    engines: list[str]
    detail: str | None = None


class EngineInfo(BaseModel):
    name: str
    supported_formats: list[str]
    requires_gpu: bool


class EngineListResponse(BaseModel):
    engines: list[EngineInfo]


class SyncConvertResponse(BaseModel):
    """Inline response for the sync endpoint (md output only)."""

    model_config = ConfigDict(extra="forbid")

    filename: str
    output_format: OutputFormat
    engine: str
    confidence: float
    duration_ms: float
    markdown: str | None = None  # populated when output_format == "md"
    detected_format: str
    fallback_chain: list[str] = Field(default_factory=list)


class JobCreatedResponse(BaseModel):
    job_id: str
    status_url: str
    result_url: str


class JobStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str
    status: JobStatus
    filename: str
    output_format: OutputFormat
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    engine: str | None = None
    confidence: float | None = None
    duration_ms: float | None = None
    error: str | None = None


class ErrorResponse(BaseModel):
    detail: str
    request_id: str | None = None
