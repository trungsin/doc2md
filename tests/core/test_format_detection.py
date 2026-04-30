"""Format detection tests.

PDF stats path uses real PyMuPDF (already a core dep), so we synthesize
tiny PDFs in temp dirs rather than carrying fixtures here.
"""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from doc2md.core.format_detection import (
    FileFeatures,
    _scan_for_formulas,
    detect_features,
)


def _make_text_pdf(path: Path, text_per_page: list[str]) -> None:
    doc = fitz.open()
    for text in text_per_page:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    doc.save(str(path))
    doc.close()


def test_detect_office_extension(tmp_path: Path) -> None:
    f = tmp_path / "report.docx"
    f.write_bytes(b"PK\x03\x04dummy")
    feats = detect_features(f)
    assert feats.suffix == ".docx"
    assert feats.is_pdf is False
    assert feats.is_scanned_pdf is False
    assert feats.has_formulas is False


def test_detect_text_pdf_not_scanned(tmp_path: Path) -> None:
    pdf = tmp_path / "text.pdf"
    long_text = "lorem ipsum " * 50
    _make_text_pdf(pdf, [long_text, long_text, long_text])
    feats = detect_features(pdf)
    assert feats.is_pdf is True
    assert feats.is_scanned_pdf is False
    assert feats.page_count == 3
    assert feats.char_density is not None
    assert feats.char_density > 100


def test_detect_scanned_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "scan.pdf"
    _make_text_pdf(pdf, ["", "", ""])
    feats = detect_features(pdf)
    assert feats.is_pdf is True
    assert feats.is_scanned_pdf is True


def test_detect_pdf_with_formulas(tmp_path: Path) -> None:
    pdf = tmp_path / "math.pdf"
    body = "Equation:\nE = mc^2 and \\frac{a}{b} + \\sum_i x_i. " * 30
    _make_text_pdf(pdf, [body])
    feats = detect_features(pdf)
    assert feats.has_formulas is True


def test_detect_handles_corrupt_pdf(tmp_path: Path) -> None:
    bogus = tmp_path / "bad.pdf"
    bogus.write_bytes(b"not a real pdf")
    feats = detect_features(bogus)
    assert feats.is_pdf is True
    assert feats.is_scanned_pdf is False
    assert feats.page_count is None


def test_features_detected_format_property() -> None:
    feats = FileFeatures(
        suffix=".pdf",
        mime="application/pdf",
        is_pdf=True,
        is_scanned_pdf=False,
        has_formulas=False,
        page_count=1,
        char_density=300.0,
    )
    assert feats.detected_format == "pdf"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("plain prose, nothing exciting here", False),
        ("\\frac{a}{b}", True),
        ("\\sum_{i=1}^n x_i", True),
        ("$$E = mc^2$$", True),
        ("\\begin{equation}x = y\\end{equation}", True),
        ("alpha beta gamma but no backslashes", False),
    ],
)
def test_scan_for_formulas(text: str, expected: bool) -> None:
    assert _scan_for_formulas(text) is expected
