"""Router tests using stub adapters — no real engines required."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from doc2md.core.ir import IRBlock, IRDocument
from doc2md.core.router import Router
from doc2md.engines.base import clear_registry, register_engine
from doc2md.utils.errors import EngineError, UnsupportedFormatError


class StubAdapter:
    """Minimal adapter stub. Configure per-test via `set_response`."""

    def __init__(
        self,
        name: str,
        formats: frozenset[str],
        confidence: float = 0.9,
        fail: bool = False,
    ) -> None:
        self.name = name
        self.supported_formats = formats
        self.requires_gpu = False
        self._confidence = confidence
        self._fail = fail
        self.calls = 0

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        self.calls += 1
        if self._fail:
            raise EngineError(engine=self.name, path=path, reason="stub failure")
        return IRDocument(
            blocks=[IRBlock(type="paragraph", content="stub")],
            source_path=path,
            source_format=path.suffix.lstrip("."),
            engine=self.name,
            confidence=self._confidence,
        )


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_registry()


def _register(adapters: list[StubAdapter]) -> None:
    for a in adapters:
        register_engine(a)


def _docx(tmp_path: Path) -> Path:
    p = tmp_path / "x.docx"
    p.write_bytes(b"PK\x03\x04")
    return p


def _png(tmp_path: Path) -> Path:
    p = tmp_path / "x.png"
    p.write_bytes(b"\x89PNG")
    return p


def _unknown(tmp_path: Path) -> Path:
    p = tmp_path / "x.dwg"
    p.write_bytes(b"???")
    return p


@pytest.mark.parametrize(
    "factory, expected_primary",
    [
        (_docx, "markitdown"),
        (_png, "markitdown"),
    ],
)
def test_detect_routes_office_and_image(
    tmp_path: Path,
    factory: Callable[[Path], Path],
    expected_primary: str,
) -> None:
    decision = Router().detect(factory(tmp_path))
    assert decision.primary_engine == expected_primary


def test_detect_unsupported_raises(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedFormatError):
        Router().detect(_unknown(tmp_path))


def test_force_engine_overrides_rules(tmp_path: Path) -> None:
    decision = Router().detect(_docx(tmp_path), force_engine="docling")
    assert decision.primary_engine == "docling"
    assert decision.fallback_chain == []


def test_convert_uses_primary_when_confident(tmp_path: Path) -> None:
    primary = StubAdapter("markitdown", frozenset({".docx"}), confidence=0.95)
    fallback = StubAdapter("docling", frozenset({".docx"}), confidence=0.85)
    _register([primary, fallback])

    doc = Router(confidence_threshold=0.7).convert(_docx(tmp_path))
    assert doc.engine == "markitdown"
    assert primary.calls == 1
    assert fallback.calls == 0


def test_convert_falls_back_on_low_confidence(tmp_path: Path) -> None:
    primary = StubAdapter("markitdown", frozenset({".docx"}), confidence=0.3)
    fallback = StubAdapter("docling", frozenset({".docx"}), confidence=0.9)
    _register([primary, fallback])

    doc = Router(confidence_threshold=0.7).convert(_docx(tmp_path))
    assert doc.engine == "docling"
    assert primary.calls == 1
    assert fallback.calls == 1


def test_convert_returns_best_effort_when_chain_low(tmp_path: Path) -> None:
    primary = StubAdapter("markitdown", frozenset({".docx"}), confidence=0.3)
    fallback = StubAdapter("docling", frozenset({".docx"}), confidence=0.4)
    _register([primary, fallback])

    doc = Router(confidence_threshold=0.7).convert(_docx(tmp_path))
    assert doc.engine == "docling"
    assert doc.confidence == 0.4


def test_convert_skips_engine_error_and_continues(tmp_path: Path) -> None:
    primary = StubAdapter("markitdown", frozenset({".docx"}), fail=True)
    fallback = StubAdapter("docling", frozenset({".docx"}), confidence=0.9)
    _register([primary, fallback])

    doc = Router().convert(_docx(tmp_path))
    assert doc.engine == "docling"


def test_convert_raises_when_all_engines_fail(tmp_path: Path) -> None:
    primary = StubAdapter("markitdown", frozenset({".docx"}), fail=True)
    fallback = StubAdapter("docling", frozenset({".docx"}), fail=True)
    _register([primary, fallback])

    with pytest.raises(EngineError):
        Router().convert(_docx(tmp_path))


def test_convert_skips_unregistered_engine(tmp_path: Path) -> None:
    fallback = StubAdapter("docling", frozenset({".docx"}), confidence=0.9)
    _register([fallback])

    doc = Router().convert(_docx(tmp_path))
    assert doc.engine == "docling"
    assert fallback.calls == 1


def _scanned_pdf(tmp_path: Path) -> Path:
    """Empty-page PDF — no text layer → format detector flags is_scanned_pdf."""
    import fitz

    pdf = tmp_path / "scan.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(pdf))
    doc.close()
    return pdf


def test_detect_routes_scanned_pdf_to_mineru(tmp_path: Path) -> None:
    decision = Router().detect(_scanned_pdf(tmp_path))
    assert decision.primary_engine == "mineru"
    assert decision.is_scanned_pdf is True
    assert "docling" in decision.fallback_chain


def test_disable_engines_drops_mineru_from_chain(tmp_path: Path) -> None:
    """--no-gpu path: MinerU vanishes from primary + fallback; Docling promoted."""
    decision = Router(disable_engines=frozenset({"mineru"})).detect(_scanned_pdf(tmp_path))
    assert decision.primary_engine == "docling"
    assert "mineru" not in decision.fallback_chain
    assert "[disabled=" in decision.rationale


def test_disable_engines_keeps_other_rules_intact(tmp_path: Path) -> None:
    """Office routing unaffected when MinerU is disabled."""
    decision = Router(disable_engines=frozenset({"mineru"})).detect(_docx(tmp_path))
    assert decision.primary_engine == "markitdown"
    assert decision.fallback_chain == ["docling"]
