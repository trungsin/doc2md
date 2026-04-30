---
phase: 5
title: "CLI and Library API"
status: completed
priority: P1
effort: "2d"
dependencies: [3, 4]
tier: 1
---

# Phase 05: CLI and Library API

## Overview
Expose Router + Postprocessor + Output writers via Typer CLI and clean Python library API.

## Requirements
- **Functional:** Single-file convert, batch directory convert, format selection, engine override
- **Non-functional:** CLI cold start < 5s, library import < 2s (lazy engine load)

## Library API

```python
from doc2md import convert, ConvertOptions

result = convert(
    "input.pdf",
    output_format="bundle",         # md | bundle | json | all
    output_dir="./out",
    engine=None,                    # None=auto-route; "docling"|"markitdown"|"mineru"
    chunk_max_tokens=512,
    confidence_threshold=0.7,
)
print(result.output_paths)          # list[Path]
print(result.engine_used)
print(result.confidence)
```

## CLI Surface

```bash
# Single file
doc2md convert input.pdf --format bundle -o ./out

# Batch
doc2md convert ./inputs/ --format json -o ./out --recursive

# Force engine
doc2md convert hard.pdf --engine mineru

# Inspect routing decision (no convert)
doc2md inspect input.pdf

# List engines + formats
doc2md engines
doc2md formats
```

## Related Code Files
- Create: `src/doc2md/cli/main.py` (Typer `app`)
- Create: `src/doc2md/cli/commands/convert.py`
- Create: `src/doc2md/cli/commands/inspect.py`
- Create: `src/doc2md/cli/commands/info.py` (engines, formats)
- Modify: `src/doc2md/__init__.py` (export `convert`, `ConvertOptions`, `ConvertResult`)
- Create: `src/doc2md/api_lib.py` (the `convert()` function — top-level facade)
- Create: `tests/cli/test_*.py` using Typer's `CliRunner`

## Implementation Steps
1. **Library facade** (`api_lib.py`):
   - `convert()` function: thin orchestration over Router + Postprocessor + writer
   - Returns `ConvertResult` Pydantic: `output_paths`, `engine_used`, `confidence`, `duration_ms`
2. **Lazy import:** keep `__init__.py` light; engines imported only when adapter loaded
3. **CLI commands** (Typer):
   - `convert`: positional INPUT (file or dir), `--format`, `--output-dir`, `--engine`, `--recursive`, `--workers N`, `--confidence-threshold`
   - `inspect`: print `RoutingDecision` JSON (debug aid)
   - `engines`: tabulated list with `requires_gpu`, supported formats
   - `formats`: list output formats with descriptions
4. **Batch processing:** `concurrent.futures.ThreadPoolExecutor` (default workers = `min(cpu_count, 4)`); progress bar via `rich`
5. **Error handling:**
   - Per-file errors logged but don't kill batch (`--strict` to fail-fast)
   - Exit codes: 0 success, 1 partial failure, 2 fatal config error
6. **Output dir conflict:** error if exists and not empty unless `--force`

## Success Criteria
- [ ] `doc2md convert sample.docx -o /tmp/out` produces `out/sample.md`
- [ ] `doc2md convert ./fixtures/ --recursive` processes all supported files
- [ ] `from doc2md import convert; convert(...)` works without CLI deps
- [ ] CLI cold start < 5s, library import < 2s (measured in test)
- [ ] Batch resilience: 1 failing file doesn't abort the rest

## Risk Assessment
- **Typer + Pydantic v2 compat:** verify Typer ≥ 0.12 supports Annotated types
- **Workers > GPU memory:** Phase 08 will add GPU-aware concurrency limit; for now, document `--workers 1` for GPU engines
