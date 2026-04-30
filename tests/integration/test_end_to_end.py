"""End-to-end pipeline tests — sample file → convert() → assert outputs.

Marked `integration` so default `pytest -m "not gpu and not integration"`
skips them on CI. Runs locally with `pytest -m integration`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from doc2md import convert

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("output_format", ["md", "bundle", "json", "all"])
def test_convert_produces_outputs_for_each_format(
    sample_docx: Path, tmp_path: Path, output_format: str
) -> None:
    out = tmp_path / "out"
    result = convert(
        sample_docx,
        output_format=output_format,  # type: ignore[arg-type]
        output_dir=out,
    )
    assert result.engine_used == "markitdown"
    assert result.confidence > 0
    assert all(p.exists() for p in result.output_paths)


def test_convert_json_payload_has_chunks_and_assets(sample_docx: Path, tmp_path: Path) -> None:
    result = convert(sample_docx, output_format="json", output_dir=tmp_path / "out")
    payload = json.loads(result.output_paths[0].read_text(encoding="utf-8"))
    assert payload["source"]["format"] == "docx"
    assert payload["chunks"], "expected at least one chunk"
    assert payload["chunks"][0]["heading_path"] == [sample_docx.stem.title()]
    assert "Body for" in payload["markdown"]


def test_convert_markdown_normalized_starts_with_h1(sample_text_pdf: Path, tmp_path: Path) -> None:
    result = convert(sample_text_pdf, output_format="md", output_dir=tmp_path / "out")
    text = result.output_paths[0].read_text(encoding="utf-8")
    # Stub seeds H1; postprocessor must keep it H1.
    assert text.lstrip().startswith("# ")


def test_convert_routes_pdf_to_docling_per_default_rules(
    sample_text_pdf: Path, tmp_path: Path
) -> None:
    result = convert(sample_text_pdf, output_format="md", output_dir=tmp_path / "out")
    assert result.routing_decision.primary_engine == "docling"
    assert result.engine_used == "docling"


def test_convert_routes_office_to_markitdown_per_default_rules(
    sample_docx: Path, tmp_path: Path
) -> None:
    result = convert(sample_docx, output_format="md", output_dir=tmp_path / "out")
    assert result.routing_decision.primary_engine == "markitdown"
    assert result.engine_used == "markitdown"
