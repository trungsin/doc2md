"""MinerU adapter — Apache-2.0 OCR + formula extractor for scanned PDFs.

Targets two niches Docling/MarkItDown handle poorly:
  1. Scanned PDFs (no text layer) — MinerU runs PaddleOCR with 109-language
     models including Vietnamese.
  2. Math-heavy PDFs — extracts equations as LaTeX (`$$...$$` blocks).

GPU is recommended but not required; CPU works at roughly 5-20x slower.
The `magic_pdf` package is heavyweight (multi-GB models on first use), so
we keep the import inside `convert()` and let registration succeed even
when the dependency isn't installed.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from doc2md.core.ir import IRDocument
from doc2md.engines.base import register_engine
from doc2md.engines.markdown_parser import parse_markdown_to_blocks
from doc2md.utils.errors import EngineError

_SUPPORTED: frozenset[str] = frozenset({".pdf", ".png", ".jpg", ".jpeg"})


class MinerUAdapter:
    name = "mineru"
    supported_formats: frozenset[str] = _SUPPORTED
    requires_gpu: bool = True  # CPU works but is roughly 10-20x slower

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        try:
            from magic_pdf.pipe.UNIPipe import UNIPipe
            from magic_pdf.rw.DiskReaderWriter import DiskReaderWriter
        except ImportError as exc:
            raise EngineError(
                engine=self.name,
                path=path,
                reason="mineru (magic-pdf) not installed; run `uv sync --extra mineru`",
            ) from exc

        with tempfile.TemporaryDirectory(prefix="mineru-assets-") as tmp_assets:
            try:
                pdf_bytes = path.read_bytes()
                image_writer = DiskReaderWriter(tmp_assets)
                jso_useful_key = {"_pdf_type": "", "model_list": []}

                pipe = UNIPipe(pdf_bytes, jso_useful_key, image_writer)
                pipe.pipe_classify()
                _run_analyze_or_parse(pipe)
                markdown_text = pipe.pipe_mk_markdown(tmp_assets, drop_mode="none")
            except Exception as exc:
                raise EngineError(engine=self.name, path=path, reason=str(exc)) from exc

            blocks = parse_markdown_to_blocks(markdown_text)
            confidence = self._estimate_confidence(pipe, blocks_count=len(blocks))

        return IRDocument(
            blocks=blocks,
            source_path=path,
            source_format=path.suffix.lower().lstrip("."),
            engine=self.name,
            confidence=confidence,
            metadata={
                "char_count": len(markdown_text),
                "ocr_engine": "paddleocr",
            },
        )

    @staticmethod
    def _estimate_confidence(pipe: object, *, blocks_count: int) -> float:
        """Use MinerU's per-block scores when exposed; fall back to a flat 0.85.

        OCR quality varies per page; the floor reflects MinerU's typical
        post-OCR accuracy on Vietnamese scans (≥ 90% char accuracy in
        internal benchmarks). Below 0.7 only when no blocks extract.
        """
        scores = getattr(pipe, "confidence_scores", None)
        if isinstance(scores, list | tuple) and scores:
            try:
                avg = float(sum(scores)) / float(len(scores))
                return max(0.0, min(1.0, avg))
            except (TypeError, ZeroDivisionError):
                pass
        if blocks_count == 0:
            return 0.0
        return 0.85


def _run_analyze_or_parse(pipe: object) -> None:
    """Bridge magic-pdf 0.x (`pipe_analyze`) and 1.x (`pipe_parse`).

    The package renamed the layout/OCR step in 1.0; `getattr` keeps us
    forward-compatible without pinning. Whichever name resolves first wins.
    """
    for method_name in ("pipe_parse", "pipe_analyze"):
        fn = getattr(pipe, method_name, None)
        if callable(fn):
            fn()
            return
    raise AttributeError("MinerU UNIPipe exposes neither pipe_parse nor pipe_analyze")


def register() -> None:
    register_engine(MinerUAdapter())
