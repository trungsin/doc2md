"""Batch CLI tests — mixed-type directories, error isolation, parallelism."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from doc2md.cli.main import app

pytestmark = pytest.mark.integration

runner = CliRunner()


def test_batch_converts_mixed_types(mixed_input_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = runner.invoke(app, ["convert", str(mixed_input_dir), "-o", str(out), "-f", "md"])
    assert result.exit_code == 0, result.output
    md_files = sorted(p.name for p in out.glob("*.md"))
    assert md_files == ["sample-doc.md", "sample-sheet.md", "sample-text.md"]


def test_batch_recursive_walks_subdirs(tmp_path: Path, sample_docx: Path) -> None:
    inputs = tmp_path / "in"
    sub = inputs / "sub"
    sub.mkdir(parents=True)
    (inputs / "top.docx").write_bytes(sample_docx.read_bytes())
    (sub / "deep.docx").write_bytes(sample_docx.read_bytes())

    out = tmp_path / "out"
    result = runner.invoke(app, ["convert", str(inputs), "-o", str(out), "-f", "md", "-r"])
    assert result.exit_code == 0, result.output
    assert (out / "top.md").exists()
    assert (out / "deep.md").exists()


def test_batch_with_two_workers_smoke(mixed_input_dir: Path, tmp_path: Path) -> None:
    """Smoke: -w 2 doesn't crash and still produces all outputs.

    Doesn't assert wall-clock speedup — fixture work dominates with stubs.
    """
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        ["convert", str(mixed_input_dir), "-o", str(out), "-f", "json", "-w", "2"],
    )
    assert result.exit_code == 0, result.output
    json_files = list(out.glob("*.json"))
    assert len(json_files) == 3
