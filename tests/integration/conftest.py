"""Integration-test fixtures: register stub adapters that mimic real engines.

Real engine adapters (MarkItDown, Docling) are gated behind the `engines`
extra and not installed in CI. These stubs let us run the full pipeline
(router → adapter → postprocessor → writers) end-to-end without ML deps,
which is enough to catch contract/integration bugs.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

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
                IRBlock(
                    type="table",
                    content="| col1 | col2 |\n|---|---|\n| 1 | 2 |",
                ),
            ],
            source_path=path,
            source_format=path.suffix.lstrip("."),
            engine=self.name,
            confidence=0.92,
            metadata={"page_count": 1},
        )


class _StubDocling(_StubMarkItDown):
    """Narrower scope than the MarkItDown stub so router asserts are observable.

    Real Docling targets PDF/images; mirroring that keeps routing tests honest.
    """

    name = "docling"
    supported_formats = frozenset({".pdf", ".png", ".jpg", ".jpeg"})


class _StubMinerU(_StubMarkItDown):
    """Scanned-PDF / formula route. `requires_gpu=True` lets --no-gpu drop it."""

    name = "mineru"
    supported_formats = frozenset({".pdf", ".png", ".jpg", ".jpeg"})
    requires_gpu = True


@pytest.fixture(autouse=True)
def _stub_engines() -> Iterator[None]:
    # Pre-registering all stubs makes ensure_default_engines_registered()
    # short-circuit (its guard checks each engine name), so the real
    # adapters' lazy imports never run. No monkeypatch needed.
    clear_registry()
    register_engine(_StubMarkItDown())
    register_engine(_StubDocling())
    register_engine(_StubMinerU())
    yield
    clear_registry()
