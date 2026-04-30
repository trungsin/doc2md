---
phase: 1
title: "Setup and Scaffolding"
status: completed
priority: P1
effort: "2d"
completed: 2026-04-29
dependencies: []
tier: 1
---

# Phase 01: Setup and Scaffolding

## Overview
Bootstrap Python package skeleton with `uv` packaging, layout module structure, base config, and minimal CI for type-check + lint.

## Requirements
- **Functional:** Importable package `doc2md`, runnable entrypoint stub, reproducible install via `uv sync`
- **Non-functional:** Python 3.11+, lockfile committed, < 30s cold install for slim profile

## Architecture

```
doc2md/
├── pyproject.toml          # uv-managed, dependency groups: core, gpu, dev
├── uv.lock
├── README.md
├── src/doc2md/
│   ├── __init__.py         # public API: convert(), Document
│   ├── core/               # IR, router, post-processor
│   ├── engines/            # adapter implementations
│   ├── output/             # md / bundle / json formatters
│   ├── cli/                # Typer entrypoint
│   ├── api/                # FastAPI app (Phase 09)
│   └── utils/              # logging, config, errors
├── tests/
│   └── fixtures/           # sample DOCX/XLSX/PDF
└── docker/
    ├── Dockerfile.cpu
    └── Dockerfile.gpu      # Phase 08
```

## Related Code Files
- Create: `pyproject.toml`, `src/doc2md/__init__.py`, `src/doc2md/utils/logging.py`, `src/doc2md/utils/config.py`, `src/doc2md/utils/errors.py`, `.gitignore`, `.python-version`, `README.md`
- Create CI: `.github/workflows/ci.yml` (ruff + mypy + pytest)

## Implementation Steps
1. `uv init --package doc2md --python 3.11`
2. Define dependency groups in `pyproject.toml`:
   - `core`: typer, pydantic, pyyaml, pymupdf, python-magic
   - `engines`: markitdown, docling
   - `gpu`: torch (CUDA), torchvision (defer install via optional extra)
   - `dev`: ruff, mypy, pytest, pytest-cov
3. Create `src/doc2md/utils/errors.py` with `Doc2MdError` base + `EngineError`, `RouterError`, `OutputError`
4. Create `src/doc2md/utils/config.py` — Pydantic settings: `Doc2MdConfig` (output_dir, tmp_dir, default_engine, gpu_enabled, log_level)
5. Create `src/doc2md/utils/logging.py` — structlog or stdlib logging with JSON formatter
6. Define `pyproject.toml` entry: `[project.scripts] doc2md = "doc2md.cli.main:app"`
7. Setup ruff + mypy strict configs
8. CI workflow: `uv sync --all-extras --dev && uv run ruff check && uv run mypy src && uv run pytest`

## Success Criteria
- [x] `uv sync` succeeds < 30s
- [x] `python -c "import doc2md"` works
- [x] `doc2md --help` runs (stub)
- [x] CI green on PR (workflow defined; matrix: ubuntu+macos × py3.11+3.12)

## Completion Notes (2026-04-29)
- Coverage: 93% on Phase 01 modules
- 11 smoke tests pass: error hierarchy, config validation, env override, JSON logging, CLI version + help
- Code review: DONE_WITH_CONCERNS — concerns documented in `reports/code-reviewer-260429-2245-phase-01-scaffolding.md`
- Concerns addressed inline: macOS py3.11 added to CI matrix, `tmp_dir` cross-platform via `tempfile.gettempdir()`, `tests/fixtures/` skeleton created
- Concerns deferred (resolve at relevant phase): config `frozen=True` + CLI override (Phase 05), engine registry vs Literal expansion (Phase 07), logging handler clear behaviour with uvicorn (Phase 09)

## Risk Assessment
- **uv version drift:** pin uv version in CI via `astral-sh/setup-uv@v3`
- **Python 3.11 vs 3.12:** test matrix both, lock to 3.11 minimum
