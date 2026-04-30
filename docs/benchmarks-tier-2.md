# Tier 2 Benchmarks

Reproducible quality + speed comparison across `markitdown`, `docling`,
and `mineru` over the project fixture corpus.

## How to Run

```bash
uv run python scripts/benchmark.py \
    --fixtures tests/fixtures \
    --engines markitdown,docling,mineru \
    --output benchmarks/results-$(date +%Y-%m-%d).json \
    --repeat 3
```

Outputs:
- `benchmarks/results-{date}.json` — structured rows (engine × fixture)
- `benchmarks/results-{date}.md` — comparison table + per-engine aggregates

`--repeat N` runs each cell N times and reports the median (errors short-circuit).

## What's Measured

Structural metrics only (cheap, deterministic):

| Metric | Source |
|---|---|
| `duration_ms` | wall clock around `adapter.convert()` |
| `confidence` | adapter-reported score |
| `chars` | sum of `len(block.content)` |
| `headings` | `block.type == "heading"` count |
| `tables` | `block.type == "table"` count |
| `blocks` | total IR blocks |

Subjective accuracy (Vietnamese OCR character accuracy, formula
roundtrip, layout fidelity) is *not* automated — record results in the
"Manual Notes" section below per release.

## Expected Profile (initial corpus)

| Format | Best engine | Why |
|---|---|---|
| `.docx` / `.xlsx` | markitdown | Native Office handling, no GPU |
| Digital `.pdf` | docling | Layout-aware, table preservation |
| Scanned `.pdf` | mineru | OCR (PaddleOCR), 109 languages |
| Math-heavy `.pdf` | mineru | LaTeX equation extraction |
| `.png` / `.jpg` | markitdown → mineru | Diagrams vs scans |

## Confidence Thresholds (current)

`Router.confidence_threshold = 0.7` (default). Per-engine floors:

- markitdown: returns 0.92 on success
- docling: 0.80 if no per-block scores; averages scores when present
- mineru: 0.85 if no per-block scores; 0.0 if zero blocks extracted

Reduce the threshold if benchmarks show too many low-confidence falls
through to weaker engines on documents that succeeded structurally.

## Manual Notes

Append after each benchmark run. Format:

> **{date}** — {git sha}
> *Vietnamese scan corpus (5 PDFs):* MinerU char-accuracy {x}%; failure
> modes; representative diff vs ground truth.
> *Tables:* preservation rate per engine.
> *Equations:* roundtrip vs original LaTeX.

(empty until first run)

## CI Integration

Weekly job (TBD): cron-trigger this script in the GPU image, post diff
vs prior week to a release-notes channel. Defer until Phase 10
deployment is stable.
