"""MinerU adapter tests.

The real `magic-pdf` package is huge (multi-GB models on first OCR run)
and isn't installed in CI. We verify metadata, lazy-import behavior, and
the EngineError fallback so the router can route around a missing dep.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from doc2md.engines.mineru_adapter import MinerUAdapter
from doc2md.utils.errors import EngineError

HAS_MINERU = importlib.util.find_spec("magic_pdf") is not None


def test_adapter_metadata() -> None:
    a = MinerUAdapter()
    assert a.name == "mineru"
    assert ".pdf" in a.supported_formats
    assert ".png" in a.supported_formats
    assert a.requires_gpu is True


def test_missing_engine_raises_engine_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """If magic_pdf is unavailable, raise EngineError so the router can fall back."""

    import builtins

    real_import = builtins.__import__

    def fail(name: str, *args: object, **kwargs: object) -> object:
        if name == "magic_pdf" or name.startswith("magic_pdf."):
            raise ImportError("simulated missing")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", fail)
    with pytest.raises(EngineError) as exc_info:
        MinerUAdapter().convert(Path("/tmp/x.pdf"))
    assert exc_info.value.engine == "mineru"
    assert "mineru" in exc_info.value.reason.lower()


@pytest.mark.gpu
@pytest.mark.skipif(not HAS_MINERU, reason="magic-pdf not installed")
def test_convert_real_pdf(tmp_path: Path) -> None:
    """Smoke test against a real (tiny) PDF — only runs when extras + GPU available."""
    import fitz

    pdf = tmp_path / "smoke.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "MinerU smoke test", fontsize=12)
    doc.save(str(pdf))
    doc.close()

    result = MinerUAdapter().convert(pdf)
    assert result.engine == "mineru"
    assert result.source_format == "pdf"
    assert result.confidence > 0
