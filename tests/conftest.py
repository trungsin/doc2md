"""Shared fixtures across the whole test suite.

`sample_*` fixtures synthesize tiny real files (PDF via PyMuPDF; ZIP-magic
stubs for office formats) so tests don't need a curated binary corpus.
The stub adapter from `tests/cli/conftest.py` is scoped to that package
and is NOT applied here — keep that test isolation.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import fitz
import pytest


@pytest.fixture
def sample_text_pdf(tmp_path: Path) -> Path:
    """One-page PDF with prose — exercises text-density (not scanned)."""
    pdf = tmp_path / "sample-text.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "lorem ipsum dolor sit amet " * 30, fontsize=11)
    doc.save(str(pdf))
    doc.close()
    return pdf


@pytest.fixture
def sample_scanned_pdf(tmp_path: Path) -> Path:
    """Empty-page PDF — looks scanned (no text layer)."""
    pdf = tmp_path / "sample-scan.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(pdf))
    doc.close()
    return pdf


@pytest.fixture
def sample_docx(tmp_path: Path) -> Path:
    """Minimum DOCX shape — ZIP magic only. Real conversion needs MarkItDown."""
    p = tmp_path / "sample.docx"
    p.write_bytes(b"PK\x03\x04")
    return p


@pytest.fixture
def sample_xlsx(tmp_path: Path) -> Path:
    p = tmp_path / "sample.xlsx"
    p.write_bytes(b"PK\x03\x04")
    return p


@pytest.fixture
def sample_png(tmp_path: Path) -> Path:
    p = tmp_path / "sample.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n")
    return p


@pytest.fixture
def mixed_input_dir(
    tmp_path: Path,
    sample_text_pdf: Path,
    sample_docx: Path,
    sample_xlsx: Path,
) -> Iterator[Path]:
    """Directory with one of each common type — feeds batch tests.

    Stems must be distinct so batch-mode output collision detection passes.
    """
    src = tmp_path / "mixed"
    src.mkdir()
    rename = {
        sample_text_pdf: "sample-text.pdf",
        sample_docx: "sample-doc.docx",
        sample_xlsx: "sample-sheet.xlsx",
    }
    for original, new_name in rename.items():
        (src / new_name).write_bytes(original.read_bytes())
    yield src
