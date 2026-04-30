"""Format and content-feature detection for routing decisions.

Combines extension + magic bytes + (for PDFs) PyMuPDF text-density and
formula heuristics. Heavy deps (`pymupdf`, `python-magic`) imported lazily
so callers that only inspect extensions stay snappy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Threshold: average chars per page below this = treat as scanned PDF.
# Tuned empirically; refine in Phase 07 against benchmark fixtures.
SCANNED_TEXT_DENSITY = 100

# Permissive — any one of these patterns in extracted text triggers
# the formula-aware route. False positives cost a slower engine; false
# negatives cost a wrong engine choice. Tilt towards recall.
_FORMULA_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\\(?:frac|sum|int|sqrt|alpha|beta|gamma|delta|theta|lambda|sigma|pi)(?![a-zA-Z])"),
    re.compile(r"\\[a-zA-Z]+\{"),
    re.compile(r"\$\$.+?\$\$", re.DOTALL),
    re.compile(r"\\begin\{(?:equation|align|matrix)\}"),
)


@dataclass(frozen=True)
class FileFeatures:
    """What we know about a file before picking an engine."""

    suffix: str
    mime: str | None
    is_pdf: bool
    is_scanned_pdf: bool
    has_formulas: bool
    page_count: int | None
    char_density: float | None  # chars per page; None for non-PDFs

    @property
    def detected_format(self) -> str:
        return self.suffix.lstrip(".") or (self.mime or "unknown")


def detect_features(path: Path) -> FileFeatures:
    """Inspect file → `FileFeatures`. Never raises on inspection failures —
    we degrade gracefully so the router can still attempt conversion."""
    suffix = path.suffix.lower()
    mime = _detect_mime(path)
    is_pdf = suffix == ".pdf" or (mime == "application/pdf")

    if not is_pdf:
        return FileFeatures(
            suffix=suffix,
            mime=mime,
            is_pdf=False,
            is_scanned_pdf=False,
            has_formulas=False,
            page_count=None,
            char_density=None,
        )

    page_count, char_density, sample_text = _pdf_stats(path)
    is_scanned = char_density is not None and char_density < SCANNED_TEXT_DENSITY
    has_formulas = bool(sample_text) and _scan_for_formulas(sample_text)

    return FileFeatures(
        suffix=suffix,
        mime=mime,
        is_pdf=True,
        is_scanned_pdf=is_scanned,
        has_formulas=has_formulas,
        page_count=page_count,
        char_density=char_density,
    )


def _detect_mime(path: Path) -> str | None:
    try:
        import magic
    except ImportError:
        return None
    try:
        return str(magic.from_file(str(path), mime=True))
    except Exception:
        return None


def _pdf_stats(path: Path) -> tuple[int | None, float | None, str]:
    """Returns (page_count, chars_per_page, sample_text)."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return None, None, ""

    try:
        with fitz.open(str(path)) as doc:
            page_count = doc.page_count
            if page_count == 0:
                return 0, 0.0, ""
            sample_pages = min(page_count, 5)
            chunks: list[str] = []
            for idx in range(sample_pages):
                page = doc.load_page(idx)
                chunks.append(page.get_text("text") or "")
            sampled_text = "\n".join(chunks)
            density = len(sampled_text) / sample_pages
            return page_count, density, sampled_text
    except Exception:
        return None, None, ""


def _scan_for_formulas(text: str) -> bool:
    return any(pat.search(text) for pat in _FORMULA_PATTERNS)
