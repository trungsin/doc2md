"""MarkItDown adapter tests.

Real engine calls are gated behind `markitdown` import; if not installed,
tests skip. Synthetic tests verify error handling without the dep.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from doc2md.engines.markitdown_adapter import MarkItDownAdapter
from doc2md.utils.errors import EngineError

HAS_MARKITDOWN = importlib.util.find_spec("markitdown") is not None


def test_adapter_metadata() -> None:
    a = MarkItDownAdapter()
    assert a.name == "markitdown"
    assert ".docx" in a.supported_formats
    assert ".xlsx" in a.supported_formats
    assert a.requires_gpu is False


def test_missing_engine_raises_engine_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """If markitdown is removed at import time, raise EngineError, not ImportError."""

    import builtins

    real_import = builtins.__import__

    def fail(name: str, *args: object, **kwargs: object) -> object:
        if name == "markitdown" or name.startswith("markitdown."):
            raise ImportError("simulated missing")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", fail)
    with pytest.raises(EngineError) as exc_info:
        MarkItDownAdapter().convert(Path("/tmp/x.docx"))
    assert exc_info.value.engine == "markitdown"


@pytest.mark.skipif(not HAS_MARKITDOWN, reason="markitdown not installed")
def test_convert_simple_html(tmp_path: Path) -> None:
    html = tmp_path / "sample.html"
    html.write_text(
        "<html><body><h1>Title</h1><p>Hello world.</p></body></html>",
        encoding="utf-8",
    )
    doc = MarkItDownAdapter().convert(html)
    assert doc.engine == "markitdown"
    assert doc.source_format == "html"
    assert doc.confidence >= 0.8
    types = [b.type for b in doc.blocks]
    assert "heading" in types or "paragraph" in types
