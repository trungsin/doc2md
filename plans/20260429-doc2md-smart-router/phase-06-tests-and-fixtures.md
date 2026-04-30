---
phase: 6
title: "Tests and Fixtures"
status: completed
priority: P1
effort: "2d"
dependencies: [5]
tier: 1
---

# Phase 06: Tests and Fixtures

## Overview
Curate sample corpus across 4 complexity levels and build comprehensive test suite covering router, adapters, post-processor, output formats, CLI, and library.

## Requirements
- **Functional:** Coverage ≥ 80% for `core/`, `output/`. Smoke tests for each engine.
- **Non-functional:** Fast unit tests < 30s total. Integration tests gated behind `pytest -m integration`.

## Fixture Corpus

```
tests/fixtures/
├── simple/
│   ├── basic.docx              # plain text + 1 heading
│   ├── basic.xlsx              # 1 sheet, no formula
│   └── basic.pdf               # text-only
├── complex/
│   ├── multicolumn.pdf         # 2-column layout
│   ├── tables.pdf              # nested tables
│   ├── tables.xlsx             # multi-sheet, formulas
│   └── images.docx             # embedded images + captions
├── scanned/
│   ├── scan-en.pdf             # English OCR test
│   └── scan-vi.pdf             # Vietnamese OCR test (defer to Phase 07)
└── formulas/
    ├── math-paper.pdf          # LaTeX formulas
    └── physics.docx            # MathML embedded
```

Source fixtures from Creative Commons / public domain (arXiv, Wikipedia exports). License notes in `tests/fixtures/README.md`.

## Related Code Files
- Create: `tests/conftest.py` (shared fixtures: tmp_outdir, sample_paths)
- Create: `tests/integration/test_end_to_end.py`
- Create: `tests/integration/test_batch.py`
- Create: `tests/fixtures/README.md` + LICENSE attributions
- Modify: `pyproject.toml` (add pytest markers: `unit`, `integration`, `gpu`)

## Implementation Steps
1. **Fixture sourcing:**
   - Curate ~10 small docs (< 5MB total)
   - Document each: source URL, license, notable features
2. **Unit tests** (existing per-phase):
   - Router: synthetic IRDocument fixtures, no real engine calls
   - Adapters: real engine calls but on smallest fixtures, marked `unit` if < 2s
   - Post-processor: pure-function tests with hand-built IR
3. **Integration tests:**
   - `test_end_to_end`: parametrize over `(fixture, format) → assert output exists + non-empty`
   - `test_batch`: directory of mixed types → all converted, error report correct
4. **CLI tests:** Typer `CliRunner`, snapshot expected output where stable
5. **Performance smoke:**
   - Assert library import < 2s
   - Assert single small DOCX convert < 3s (CPU)
6. **Coverage config:** `pytest --cov=src/doc2md --cov-fail-under=80`
7. **CI matrix:** Python 3.11 + 3.12 on Linux; macOS (Apple Silicon) for one job

## Success Criteria
- [ ] Coverage ≥ 80% for `core/`, `output/`, ≥ 70% overall
- [ ] All unit tests < 30s total
- [ ] Integration tests pass on all 4 complexity tiers (excluding `scanned/scan-vi.pdf` until Phase 07)
- [ ] CI green with markers: `pytest -m "not gpu"` runs on CPU runners

## Risk Assessment
- **Fixture license:** verify all CC0/CC-BY; document in fixtures README
- **Flaky engine outputs:** assert structural properties (block count, types) not exact strings
- **CI runtime budget:** if integration > 5min, split into separate workflow

## Tier 1 Exit Criteria
End of Phase 06 = Tier 1 complete. Validate:
- [ ] Library + CLI usable end-to-end on sample DOCX/XLSX/text-PDF
- [ ] All 3 output formats working
- [ ] Documented limitation: scanned PDF + formula → wait Phase 07
