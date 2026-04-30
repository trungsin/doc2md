"""MarkItDown adapter — Microsoft's all-format converter.

Handles DOCX/XLSX/PPTX/HTML well. PDF works but layout-poor — router
gives Docling priority for PDFs. Heavy import (`from markitdown import …`)
is done lazily inside `convert()` to keep package import < 2s.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from doc2md.core.ir import IRDocument
from doc2md.engines.base import register_engine
from doc2md.engines.markdown_parser import parse_markdown_to_blocks
from doc2md.utils.errors import EngineError

# Confidence priors per format. PDF deliberately low so the router
# escalates to Docling/MinerU. Tuned in Phase 07 against the benchmark suite.
_CONFIDENCE_PRIORS: dict[str, float] = {
    ".docx": 0.85,
    ".xlsx": 0.85,
    ".pptx": 0.80,
    ".html": 0.85,
    ".csv": 0.90,
    ".pdf": 0.50,
    ".png": 0.55,
    ".jpg": 0.55,
    ".jpeg": 0.55,
}


class MarkItDownAdapter:
    name = "markitdown"
    supported_formats: frozenset[str] = frozenset(_CONFIDENCE_PRIORS.keys())
    requires_gpu: bool = False

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        try:
            from markitdown import MarkItDown
        except ImportError as exc:
            raise EngineError(
                engine=self.name,
                path=path,
                reason="markitdown not installed; run `uv sync --extra engines`",
            ) from exc

        try:
            result = MarkItDown().convert(str(path))
        except Exception as exc:
            raise EngineError(engine=self.name, path=path, reason=str(exc)) from exc

        markdown_text: str = getattr(result, "text_content", "") or ""
        blocks = parse_markdown_to_blocks(markdown_text)

        suffix = path.suffix.lower()
        confidence = _CONFIDENCE_PRIORS.get(suffix, 0.5)

        return IRDocument(
            blocks=blocks,
            source_path=path,
            source_format=suffix.lstrip("."),
            engine=self.name,
            confidence=confidence,
            metadata={
                "title": getattr(result, "title", None),
                "char_count": len(markdown_text),
            },
        )


def register() -> None:
    """Idempotent registration helper — call from package bootstrap."""
    register_engine(MarkItDownAdapter())
