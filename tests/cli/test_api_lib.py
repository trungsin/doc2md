"""Tests for the `doc2md.convert()` library facade."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from doc2md import convert


def _docx(tmp_path: Path) -> Path:
    p = tmp_path / "report.docx"
    p.write_bytes(b"PK\x03\x04")
    return p


def test_convert_md_writes_single_file(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = convert(src, output_format="md", output_dir=out)

    assert result.engine_used == "markitdown"
    assert result.confidence == 0.9
    assert result.duration_ms > 0
    assert len(result.output_paths) == 1
    md_path = result.output_paths[0]
    assert md_path == out / "report.md"
    assert md_path.read_text(encoding="utf-8").startswith("# Stub")


def test_convert_bundle_creates_assets_dir(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = convert(src, output_format="bundle", output_dir=out)
    assert result.output_paths[0].name == "report.md"


def test_convert_json_emits_rag_payload(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = convert(src, output_format="json", output_dir=out)

    json_path = result.output_paths[0]
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["source"]["engine"] == "markitdown"
    assert payload["chunks"]
    assert payload["metadata"]["confidence"] == 0.9


def test_convert_all_writes_three_outputs(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = convert(src, output_format="all", output_dir=out)
    suffixes = sorted(p.suffix for p in result.output_paths)
    assert suffixes == [".json", ".md", ".md"]


def test_convert_force_engine_overrides_router(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = convert(src, output_format="md", output_dir=out, engine="docling")
    assert result.engine_used == "docling"


def test_convert_rejects_unknown_format(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    with pytest.raises(ValueError, match="unknown output_format"):
        convert(src, output_format="xml", output_dir=tmp_path)  # type: ignore[arg-type]


def test_convert_missing_source_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        convert(tmp_path / "nope.docx", output_dir=tmp_path)


def test_convert_default_output_dir_is_source_parent(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    result = convert(src, output_format="md")
    assert result.output_paths[0].parent == src.parent


def test_convert_returns_routing_decision(tmp_path: Path) -> None:
    src = _docx(tmp_path)
    result = convert(src, output_format="md", output_dir=tmp_path / "out")
    assert result.routing_decision.primary_engine == "markitdown"
    assert "office" in result.routing_decision.rationale


def test_convert_rejects_unknown_engine(tmp_path: Path) -> None:
    from doc2md import convert as _convert

    src = _docx(tmp_path)
    with pytest.raises(ValueError, match="unknown engine"):
        _convert(src, output_format="md", output_dir=tmp_path / "out", engine="bogus")


def test_convert_accepts_typed_options(tmp_path: Path) -> None:
    from doc2md import ConvertOptions

    src = _docx(tmp_path)
    out = tmp_path / "out"
    result = convert(src, options=ConvertOptions(output_format="json", output_dir=out))
    assert result.output_paths[0].suffix == ".json"
