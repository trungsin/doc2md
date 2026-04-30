"""API runtime settings — env-driven via pydantic-settings.

Defaults match the Phase 09 spec (10MB sync limit, 24h job TTL). Overrides
via `DOC2MD_API_*` env vars without code changes — fits Docker/k8s flow.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    """Configuration loaded once at app startup. Frozen after instantiation."""

    model_config = SettingsConfigDict(
        env_prefix="DOC2MD_API_",
        case_sensitive=False,
        frozen=True,
    )

    # Endpoint behavior
    max_sync_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    max_async_upload_bytes: int = Field(default=500 * 1024 * 1024, ge=1024)
    sync_timeout_seconds: float = Field(default=30.0, gt=0.0)

    # Storage
    workdir: Path = Field(default_factory=lambda: Path("/tmp/doc2md-api"))
    job_ttl_seconds: float = Field(default=24 * 3600, gt=0.0)
    # How often the lifespan sweeper runs `cleanup_expired`.
    cleanup_interval_seconds: float = Field(default=300.0, gt=0.0)

    # Auth — when set, requests must send matching `X-API-Key` header.
    api_key: str | None = None

    # Defaults applied when caller omits the param.
    default_output_format: str = "md"
    default_confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    default_chunk_max_tokens: int = Field(default=512, ge=32)


def get_default_settings() -> ApiSettings:
    """Build settings from env once. Tests override via `app.state.settings`."""
    return ApiSettings()
