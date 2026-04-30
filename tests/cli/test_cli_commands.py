"""End-to-end CLI tests via Typer's CliRunner."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from doc2md.cli.main import app

runner = CliRunner()


def _docx(tmp_path: Path, name: str = "doc.docx") -> Path:
    p = tmp_path / name
    p.write_bytes(b"PK\x03\x04")
    return p


def test_version_command_prints_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.output.strip()


def test_engines_command_lists_registered() -> None:
    result = runner.invoke(app, ["engines"])
    assert result.exit_code == 0
    assert "markitdown" in result.output
    assert "docling" in result.output


def test_formats_command_lists_all_formats() -> None:
    result = runner.invoke(app, ["formats"])
    assert result.exit_code == 0
    for fmt in ("md", "bundle", "json", "all"):
        assert fmt in result.output


def test_inspect_command_prints_routing_decision(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    result = runner.invoke(app, ["inspect", str(src)])
    assert result.exit_code == 0
    assert "markitdown" in result.output
    assert "office" in result.output


def test_inspect_command_handles_missing_file(tmp_path: Path) -> None:
    result = runner.invoke(app, ["inspect", str(tmp_path / "nope.docx")])
    assert result.exit_code == 2


def test_convert_command_writes_md(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = runner.invoke(app, ["convert", str(src), "-o", str(out), "-f", "md"])
    assert result.exit_code == 0, result.output
    assert (out / "doc.md").exists()


def test_convert_command_batch_processes_directory(tmp_path: Path) -> None:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    _docx(inputs, "a.docx")
    _docx(inputs, "b.docx")
    out = tmp_path / "out"

    result = runner.invoke(app, ["convert", str(inputs), "-o", str(out), "-f", "md"])
    assert result.exit_code == 0, result.output
    assert (out / "a.md").exists()
    assert (out / "b.md").exists()


def test_convert_command_no_supported_files_exits_2(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    result = runner.invoke(app, ["convert", str(empty), "-o", str(tmp_path / "out")])
    assert result.exit_code == 2


def test_convert_command_force_engine(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        ["convert", str(src), "-o", str(out), "-f", "md", "--engine", "docling"],
    )
    assert result.exit_code == 0
    assert "docling" in result.output


def test_convert_command_rejects_non_empty_output_without_force(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "preexisting.txt").write_text("x")
    result = runner.invoke(app, ["convert", str(src), "-o", str(out)])
    assert result.exit_code == 2
    assert "not empty" in result.output.lower()


def test_convert_command_detects_stem_collision(tmp_path: Path) -> None:
    inputs = tmp_path / "inputs"
    sub_a = inputs / "a"
    sub_b = inputs / "b"
    sub_a.mkdir(parents=True)
    sub_b.mkdir(parents=True)
    _docx(sub_a, "report.docx")
    _docx(sub_b, "report.docx")
    out = tmp_path / "out"
    result = runner.invoke(app, ["convert", str(inputs), "-o", str(out), "-f", "md", "-r"])
    assert result.exit_code == 2
    assert "stem collision" in result.output.lower()


def test_convert_command_force_overwrites_non_empty(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "preexisting.txt").write_text("x")
    result = runner.invoke(app, ["convert", str(src), "-o", str(out), "--force"])
    assert result.exit_code == 0
