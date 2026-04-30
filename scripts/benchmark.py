"""Benchmark runner — every (engine x fixture) cell, write a structured report.

Usage:
    uv run python scripts/benchmark.py \
        --fixtures tests/fixtures \
        --engines markitdown,docling,mineru \
        --output benchmarks/results-2026-04-29.json

Outputs:
    {output}.json — raw rows, one per (engine, fixture)
    {output}.md   — readable comparison table

Quality scoring is structural only (heading count, table count, char count).
Subjective accuracy stays in `docs/benchmarks-tier-2.md` notes.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from doc2md.api_lib import ensure_default_engines_registered
from doc2md.core.ir import IRDocument
from doc2md.engines.base import get_engine

_SUPPORTED_SUFFIXES = frozenset(
    {".docx", ".xlsx", ".pptx", ".html", ".csv", ".pdf", ".png", ".jpg", ".jpeg"}
)


@dataclass
class _Row:
    engine: str
    fixture: str
    suffix: str
    duration_ms: float
    confidence: float
    chars: int
    headings: int
    tables: int
    blocks: int
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _structural_metrics(doc: IRDocument) -> tuple[int, int, int]:
    headings = sum(1 for b in doc.blocks if b.type == "heading")
    tables = sum(1 for b in doc.blocks if b.type == "table")
    chars = sum(len(b.content) for b in doc.blocks)
    return headings, tables, chars


def _run_one(engine_name: str, fixture: Path) -> _Row:
    started = time.perf_counter()
    try:
        adapter = get_engine(engine_name)
    except KeyError:
        return _Row(
            engine=engine_name,
            fixture=fixture.name,
            suffix=fixture.suffix,
            duration_ms=0.0,
            confidence=0.0,
            chars=0,
            headings=0,
            tables=0,
            blocks=0,
            error=f"engine {engine_name!r} not registered",
        )

    try:
        doc = adapter.convert(fixture)
    except Exception as exc:
        return _Row(
            engine=engine_name,
            fixture=fixture.name,
            suffix=fixture.suffix,
            duration_ms=(time.perf_counter() - started) * 1000,
            confidence=0.0,
            chars=0,
            headings=0,
            tables=0,
            blocks=0,
            error=f"{type(exc).__name__}: {exc}",
        )

    duration_ms = (time.perf_counter() - started) * 1000
    headings, tables, chars = _structural_metrics(doc)
    return _Row(
        engine=engine_name,
        fixture=fixture.name,
        suffix=fixture.suffix,
        duration_ms=duration_ms,
        confidence=doc.confidence,
        chars=chars,
        headings=headings,
        tables=tables,
        blocks=len(doc.blocks),
        metadata=dict(doc.metadata),
    )


def _collect_fixtures(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(
        p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in _SUPPORTED_SUFFIXES
    )


def _render_markdown(rows: list[_Row], engines: list[str]) -> str:
    """Group by fixture; one column per engine: speed/confidence/structure."""
    fixtures = sorted({r.fixture for r in rows})
    lookup: dict[tuple[str, str], _Row] = {(r.engine, r.fixture): r for r in rows}

    out: list[str] = ["# Benchmark Results", ""]
    out.append(f"Engines: {', '.join(engines)}  ·  Fixtures: {len(fixtures)}")
    out.append("")

    header = "| fixture |" + "|".join(f" {e} (ms / conf / blk) " for e in engines) + "|"
    sep = "|---|" + "|".join("---" for _ in engines) + "|"
    out.append(header)
    out.append(sep)
    for fx in fixtures:
        cells: list[str] = [fx]
        for eng in engines:
            r = lookup.get((eng, fx))
            if r is None:
                cells.append("—")
            elif r.error:
                cells.append(f"ERR: {r.error[:40]}")
            else:
                cells.append(f"{r.duration_ms:.0f} / {r.confidence:.2f} / {r.blocks}")
        out.append("| " + " | ".join(cells) + " |")

    out.extend(["", "## Aggregate per engine", ""])
    out.append("| engine | runs | mean ms | median ms | failures |")
    out.append("|---|---|---|---|---|")
    for eng in engines:
        eng_rows = [r for r in rows if r.engine == eng]
        oks = [r for r in eng_rows if r.error is None]
        failures = sum(1 for r in eng_rows if r.error is not None)
        if oks:
            mean_ms = statistics.fmean(r.duration_ms for r in oks)
            median_ms = statistics.median(r.duration_ms for r in oks)
        else:
            mean_ms = median_ms = 0.0
        out.append(f"| {eng} | {len(eng_rows)} | {mean_ms:.1f} | {median_ms:.1f} | {failures} |")

    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="doc2md engine benchmark")
    parser.add_argument(
        "--fixtures",
        type=Path,
        default=Path("tests/fixtures"),
        help="Root directory of fixture files.",
    )
    parser.add_argument(
        "--engines",
        type=str,
        default="markitdown,docling,mineru",
        help="Comma-separated engine names.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("benchmarks/results.json"),
        help="JSON output path; .md companion written next to it.",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="Repeat each (engine, fixture) cell N times; report median.",
    )
    args = parser.parse_args(argv)

    fixtures = _collect_fixtures(args.fixtures)
    if not fixtures:
        print(f"[error] No fixtures under {args.fixtures}", file=sys.stderr)
        return 2

    engines = [e.strip() for e in args.engines.split(",") if e.strip()]
    ensure_default_engines_registered()

    rows: list[_Row] = []
    for fixture in fixtures:
        for engine in engines:
            samples: list[_Row] = []
            last_err: str | None = None
            for _ in range(max(1, args.repeat)):
                row = _run_one(engine, fixture)
                if row.error:
                    last_err = row.error
                    samples.append(row)
                    break  # don't retry pure failures
                samples.append(row)
            if samples and last_err is None:
                durations = [s.duration_ms for s in samples]
                merged = samples[0]
                merged.duration_ms = statistics.median(durations)
                rows.append(merged)
            else:
                rows.append(samples[-1])
            print(
                f"  {engine:>10s} x {fixture.name:<40s} "
                f"{rows[-1].duration_ms:>7.0f} ms  conf={rows[-1].confidence:.2f}"
                f"{'  [ERR]' if rows[-1].error else ''}",
                file=sys.stderr,
            )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps([r.__dict__ for r in rows], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    md_path = args.output.with_suffix(".md")
    md_path.write_text(_render_markdown(rows, engines), encoding="utf-8")

    print(f"\nJSON: {args.output}\n  MD: {md_path}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
