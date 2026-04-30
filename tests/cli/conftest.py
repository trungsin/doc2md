"""Shared CLI/api_lib fixtures: stub engine that bypasses real ML libs."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from doc2md.core.ir import IRBlock, IRDocument
from doc2md.engines.base import clear_registry, register_engine


class StubEngine:
    """Drop-in adapter for tests — no MarkItDown/Docling needed."""

    name = "markitdown"
    supported_formats = frozenset(
        {".docx", ".xlsx", ".pptx", ".html", ".csv", ".pdf", ".png", ".jpg", ".jpeg"}
    )
    requires_gpu = False

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        return IRDocument(
            blocks=[
                IRBlock(type="heading", content="Stub", level=1),
                IRBlock(type="paragraph", content=f"Converted {path.name}"),
            ],
            source_path=path,
            source_format=path.suffix.lstrip("."),
            engine=self.name,
            confidence=0.9,
        )


class StubDocling(StubEngine):
    name = "docling"


@pytest.fixture(autouse=True)
def _stub_engines(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Register stubs and short-circuit `ensure_default_engines_registered`."""
    clear_registry()
    register_engine(StubEngine())
    register_engine(StubDocling())
    monkeypatch.setattr(
        "doc2md.api_lib.ensure_default_engines_registered",
        lambda: None,
    )
    yield
    clear_registry()
