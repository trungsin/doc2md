"""Docling adapter tests. Real engine tests gated by import check."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from doc2md.engines.docling_adapter import DoclingAdapter
from doc2md.utils.errors import EngineError

HAS_DOCLING = importlib.util.find_spec("docling") is not None


def test_adapter_metadata() -> None:
    a = DoclingAdapter()
    assert a.name == "docling"
    assert ".pdf" in a.supported_formats
    assert ".docx" in a.supported_formats


def test_missing_engine_raises_engine_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def fail(name: str, *args: object, **kwargs: object) -> object:
        if name == "docling" or name.startswith("docling."):
            raise ImportError("simulated missing")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", fail)
    with pytest.raises(EngineError) as exc_info:
        DoclingAdapter().convert(Path("/tmp/x.pdf"))
    assert exc_info.value.engine == "docling"


def test_estimate_confidence_no_scores() -> None:
    class _D:
        pass

    score = DoclingAdapter._estimate_confidence(_D(), blocks_count=10)
    assert 0.0 < score <= 1.0


def test_estimate_confidence_zero_blocks() -> None:
    class _D:
        pass

    assert DoclingAdapter._estimate_confidence(_D(), blocks_count=0) == 0.0


def test_estimate_confidence_with_scores() -> None:
    class _D:
        def __init__(self) -> None:
            self.confidence_scores = [0.8, 0.9, 0.7]

    score = DoclingAdapter._estimate_confidence(_D(), blocks_count=3)
    assert score == pytest.approx(0.8, abs=0.01)
