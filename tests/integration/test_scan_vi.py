"""Vietnamese scanned PDF integration tests — uses stub MinerU adapter.

Real OCR accuracy validation lives behind the `gpu` marker; here we just
verify the routing pipeline lands on MinerU for scanned PDFs and that
`--no-gpu` (CLI) / `disable_gpu_engines=True` (lib) reroutes to Docling.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from doc2md import convert
from doc2md.cli.main import app

pytestmark = pytest.mark.integration

runner = CliRunner()


def test_scanned_pdf_routes_to_mineru(sample_scanned_pdf: Path, tmp_path: Path) -> None:
    result = convert(sample_scanned_pdf, output_format="md", output_dir=tmp_path / "out")
    assert result.routing_decision.primary_engine == "mineru"
    assert result.routing_decision.is_scanned_pdf is True
    assert result.engine_used == "mineru"


def test_disable_gpu_engines_reroutes_scan_to_docling(
    sample_scanned_pdf: Path, tmp_path: Path
) -> None:
    result = convert(
        sample_scanned_pdf,
        output_format="md",
        output_dir=tmp_path / "out",
        disable_gpu_engines=True,
    )
    assert result.routing_decision.primary_engine == "docling"
    assert "mineru" not in result.routing_decision.fallback_chain
    assert result.engine_used == "docling"


def test_cli_no_gpu_flag_skips_mineru(sample_scanned_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        ["convert", str(sample_scanned_pdf), "-o", str(out), "-f", "md", "--no-gpu"],
    )
    assert result.exit_code == 0, result.output
    md = (out / f"{sample_scanned_pdf.stem}.md").read_text(encoding="utf-8")
    assert md.lstrip().startswith("# ")
