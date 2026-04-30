"""Smoke tests for Phase 01 scaffolding.

Verify the package imports, CLI app builds, errors raise correctly, and config
loads with sane defaults. Real engine/router tests land in Phases 02+.
"""

from __future__ import annotations

import importlib
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

import doc2md
from doc2md.cli.main import app
from doc2md.utils.config import Doc2MdConfig, load_config
from doc2md.utils.errors import (
    Doc2MdError,
    EngineError,
    RouterError,
    UnsupportedFormatError,
)
from doc2md.utils.logging import configure_logging, get_logger


def test_package_version_present() -> None:
    assert doc2md.__version__ == "0.1.0"


def test_import_time_under_2s() -> None:
    """Library import must stay snappy (< 2s) — engines should be lazy-loaded."""
    start = time.perf_counter()
    importlib.reload(doc2md)
    elapsed = time.perf_counter() - start
    assert elapsed < 2.0, f"import took {elapsed:.2f}s; engines must be lazy-loaded"


def test_error_hierarchy() -> None:
    assert issubclass(EngineError, Doc2MdError)
    assert issubclass(RouterError, Doc2MdError)
    assert issubclass(UnsupportedFormatError, RouterError)


def test_engine_error_message() -> None:
    err = EngineError(engine="docling", path="/tmp/x.pdf", reason="bad page")
    assert "docling" in str(err)
    assert "x.pdf" in str(err)
    assert "bad page" in str(err)


def test_unsupported_format_error_carries_format() -> None:
    err = UnsupportedFormatError(path="/tmp/x.dwg", detected_format="application/dwg")
    assert err.detected_format == "application/dwg"
    assert err.path == Path("/tmp/x.dwg")


def test_config_defaults() -> None:
    cfg = Doc2MdConfig()
    assert cfg.default_engine == "auto"
    assert cfg.default_output_format == "md"
    assert cfg.confidence_threshold == 0.7
    assert cfg.max_workers >= 1


def test_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOC2MD_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("DOC2MD_CONFIDENCE_THRESHOLD", "0.85")
    cfg = load_config()
    assert cfg.log_level == "DEBUG"
    assert cfg.confidence_threshold == 0.85


def test_config_threshold_validation() -> None:
    with pytest.raises(ValueError):
        Doc2MdConfig(confidence_threshold=1.5)


def test_logging_setup_and_get_logger(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_output=True)
    logger = get_logger("doc2md.test")
    logger.info("hello", extra={"trace_id": "abc-123"})
    out = capsys.readouterr().out
    assert "hello" in out
    assert "abc-123" in out


def test_cli_version_command() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert doc2md.__version__ in result.stdout


def test_cli_help() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "doc2md" in result.stdout.lower()
