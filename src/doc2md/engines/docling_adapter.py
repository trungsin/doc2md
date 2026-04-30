"""Docling adapter — IBM DS4SD's layout-aware converter.

Best-in-class for complex PDF layouts, tables, and equations. We export
markdown via Docling's `export_to_markdown()` then walk it into IR. A
future enhancement (Phase 04) walks Docling's native `DoclingDocument`
tree to preserve per-block bbox/confidence metadata.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from doc2md.core.ir import IRDocument
from doc2md.engines.base import register_engine
from doc2md.engines.markdown_parser import parse_markdown_to_blocks
from doc2md.utils.errors import EngineError

_SUPPORTED: frozenset[str] = frozenset({".pdf", ".docx", ".pptx", ".html", ".png", ".jpg", ".jpeg"})


class DoclingAdapter:
    name = "docling"
    supported_formats: frozenset[str] = _SUPPORTED
    requires_gpu: bool = False  # works on CPU; GPU is roughly 5-10x faster

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        try:
            from docling.document_converter import DocumentConverter
        except ImportError as exc:
            raise EngineError(
                engine=self.name,
                path=path,
                reason="docling not installed; run `uv sync --extra engines`",
            ) from exc

        try:
            converter = DocumentConverter()
            result = converter.convert(str(path))
            doc = result.document
            markdown_text = doc.export_to_markdown()
        except Exception as exc:
            raise EngineError(engine=self.name, path=path, reason=str(exc)) from exc

        blocks = parse_markdown_to_blocks(markdown_text)
        suffix = path.suffix.lower()

        confidence = self._estimate_confidence(doc, blocks_count=len(blocks))

        return IRDocument(
            blocks=blocks,
            source_path=path,
            source_format=suffix.lstrip("."),
            engine=self.name,
            confidence=confidence,
            metadata={
                "char_count": len(markdown_text),
                "page_count": _safe_page_count(doc),
            },
        )

    @staticmethod
    def _estimate_confidence(doc: object, *, blocks_count: int) -> float:
        """Average per-block confidence if Docling exposes it; fallback heuristic.

        Docling versions vary on confidence-score availability. Heuristic
        floor of 0.75 reflects research finding that Docling outperforms
        MarkItDown by 10+pp on complex PDFs.
        """
        scores = getattr(doc, "confidence_scores", None)
        if scores:
            try:
                avg = float(sum(scores)) / float(len(scores))
                return max(0.0, min(1.0, avg))
            except (TypeError, ZeroDivisionError):
                pass
        if blocks_count == 0:
            return 0.0
        return 0.80


def _safe_page_count(doc: object) -> int | None:
    pages = getattr(doc, "pages", None)
    if pages is None:
        return None
    try:
        return len(pages)
    except TypeError:
        return None


def register() -> None:
    register_engine(DoclingAdapter())
