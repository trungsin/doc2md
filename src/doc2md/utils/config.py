"""Runtime configuration via Pydantic settings.

Env vars use prefix `DOC2MD_`, e.g. `DOC2MD_LOG_LEVEL=DEBUG`.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
EngineName = Literal["auto", "markitdown", "docling", "mineru"]
OutputFormat = Literal["md", "bundle", "json", "all"]


class Doc2MdConfig(BaseSettings):
    """Process-wide configuration. Read once at startup; immutable thereafter."""

    model_config = SettingsConfigDict(
        env_prefix="DOC2MD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    output_dir: Path = Field(default=Path("./output"))
    tmp_dir: Path = Field(default_factory=lambda: Path(tempfile.gettempdir()) / "doc2md")
    default_engine: EngineName = "auto"
    default_output_format: OutputFormat = "md"
    gpu_enabled: bool = True
    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    log_level: LogLevel = "INFO"
    max_workers: int = Field(default=4, ge=1, le=32)


def load_config() -> Doc2MdConfig:
    """Build a `Doc2MdConfig` from environment + `.env` file."""
    return Doc2MdConfig()
