"""Unit tests for `scripts/benchmark.py` — pure helpers only.

The script lives outside the package, so we load it by path via importlib
rather than `import scripts.benchmark` (no `scripts/__init__.py` registered
as a package on PYTHONPATH).
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from doc2md.core.ir import IRBlock, IRDocument

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "benchmark.py"
_MODULE_NAME = "doc2md_benchmark"


@pytest.fixture
def benchmark_mod() -> Iterator[object]:
    spec = importlib.util.spec_from_file_location(_MODULE_NAME, _SCRIPT_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # @dataclass needs the module in sys.modules to resolve `__module__`.
    sys.modules[_MODULE_NAME] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(_MODULE_NAME, None)


def _doc() -> IRDocument:
    return IRDocument(
        blocks=[
            IRBlock(type="heading", content="Title", level=1),
            IRBlock(type="paragraph", content="Hello world."),
            IRBlock(type="table", content="| a | b |\n|---|---|\n| 1 | 2 |"),
            IRBlock(type="heading", content="Sub", level=2),
        ],
        source_path=Path("/tmp/x.pdf"),
        source_format="pdf",
        engine="markitdown",
        confidence=0.9,
    )


def test_structural_metrics_counts_per_block_type(benchmark_mod: object) -> None:
    headings, tables, chars = benchmark_mod._structural_metrics(_doc())  # type: ignore[attr-defined]
    assert headings == 2
    assert tables == 1
    assert chars > 0


def test_render_markdown_produces_table_and_aggregates(benchmark_mod: object) -> None:
    rows = [
        benchmark_mod._Row(  # type: ignore[attr-defined]
            engine="markitdown",
            fixture="a.docx",
            suffix=".docx",
            duration_ms=12.5,
            confidence=0.92,
            chars=100,
            headings=2,
            tables=1,
            blocks=4,
        ),
        benchmark_mod._Row(  # type: ignore[attr-defined]
            engine="docling",
            fixture="a.docx",
            suffix=".docx",
            duration_ms=88.0,
            confidence=0.80,
            chars=100,
            headings=2,
            tables=1,
            blocks=4,
        ),
        benchmark_mod._Row(  # type: ignore[attr-defined]
            engine="docling",
            fixture="bad.pdf",
            suffix=".pdf",
            duration_ms=5.0,
            confidence=0.0,
            chars=0,
            headings=0,
            tables=0,
            blocks=0,
            error="boom",
        ),
    ]
    md = benchmark_mod._render_markdown(rows, ["markitdown", "docling"])  # type: ignore[attr-defined]
    assert "| fixture |" in md
    assert "a.docx" in md
    assert "ERR" in md
    assert "Aggregate per engine" in md
    assert "markitdown" in md and "docling" in md
