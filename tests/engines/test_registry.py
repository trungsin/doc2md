"""Engine registry tests — no real adapters required."""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar

import pytest

from doc2md.core.ir import IRDocument
from doc2md.engines.base import (
    EngineAdapter,
    clear_registry,
    get_engine,
    list_engines,
    register_engine,
    supports_format,
)


class _FakeAdapter:
    name: str = "fake"
    supported_formats: ClassVar[frozenset[str]] = frozenset({".docx", ".pdf"})
    requires_gpu: bool = False

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        return IRDocument(
            blocks=[],
            source_path=path,
            source_format=path.suffix.lstrip("."),
            engine=self.name,
            confidence=0.5,
        )


@pytest.fixture(autouse=True)
def _clean() -> None:
    clear_registry()


def test_protocol_runtime_check() -> None:
    adapter = _FakeAdapter()
    assert isinstance(adapter, EngineAdapter)


def test_register_and_get() -> None:
    a = _FakeAdapter()
    register_engine(a)
    assert get_engine("fake") is a


def test_list_engines_insertion_order() -> None:
    a, b = _FakeAdapter(), _FakeAdapter()
    b.name = "fake2"
    register_engine(a)
    register_engine(b)
    names = [e.name for e in list_engines()]
    assert names == ["fake", "fake2"]


def test_supports_format_case_insensitive() -> None:
    a = _FakeAdapter()
    assert supports_format(a, ".PDF")
    assert supports_format(a, ".pdf")
    assert not supports_format(a, ".xlsx")


def test_get_unknown_raises() -> None:
    with pytest.raises(KeyError):
        get_engine("nope")
