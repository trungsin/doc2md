"""Shared API test fixtures.

Pre-register stub engine adapters so `ensure_default_engines_registered`
short-circuits — same pattern as `tests/integration/conftest.py`. Each
test gets a fresh `TestClient` backed by its own tmp workdir + isolated
in-memory job store.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from doc2md.api.app import create_app
from doc2md.api.job_store import InMemoryJobStore
from doc2md.api.settings import ApiSettings
from doc2md.core.ir import IRBlock, IRDocument
from doc2md.engines.base import clear_registry, register_engine


class _StubMarkItDown:
    name = "markitdown"
    supported_formats = frozenset(
        {".docx", ".xlsx", ".pptx", ".html", ".csv", ".pdf", ".png", ".jpg", ".jpeg"}
    )
    requires_gpu = False

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        return IRDocument(
            blocks=[
                IRBlock(type="heading", content=path.stem.title(), level=1),
                IRBlock(type="paragraph", content=f"Body for {path.name}."),
            ],
            source_path=path,
            source_format=path.suffix.lstrip("."),
            engine=self.name,
            confidence=0.92,
            metadata={"page_count": 1},
        )


class _StubDocling(_StubMarkItDown):
    name = "docling"
    supported_formats = frozenset({".pdf", ".png", ".jpg", ".jpeg"})


class _StubMinerU(_StubMarkItDown):
    name = "mineru"
    supported_formats = frozenset({".pdf", ".png", ".jpg", ".jpeg"})
    requires_gpu = True


@pytest.fixture(autouse=True)
def _stub_engines() -> Iterator[None]:
    clear_registry()
    register_engine(_StubMarkItDown())
    register_engine(_StubDocling())
    register_engine(_StubMinerU())
    yield
    clear_registry()


@pytest.fixture
def api_workdir(tmp_path: Path) -> Path:
    workdir = tmp_path / "doc2md-api"
    workdir.mkdir()
    return workdir


@pytest.fixture
def settings(api_workdir: Path) -> ApiSettings:
    return ApiSettings(
        workdir=api_workdir,
        max_sync_upload_bytes=2 * 1024 * 1024,
        max_async_upload_bytes=4 * 1024 * 1024,
        api_key=None,
    )


@pytest.fixture
def client(settings: ApiSettings) -> Iterator[TestClient]:
    app = create_app(settings=settings, job_store=InMemoryJobStore())
    with TestClient(app) as c:
        yield c
