# doc2md Codebase Summary

## Overview

doc2md is a smart-router multi-engine converter transforming **Word / Excel / PDF → Markdown** for LLM/RAG pipelines, knowledge bases, and archival. The project implements a confidence-driven fallback system across three specialized engines, a unified internal representation (IR), and format-aware post-processing.

**Status:** Phases 01-10 complete (Tier 1, 2, 3 → v1.0 ready)  
**Language:** Python 3.11+  
**Package Manager:** uv  
**Total Codebase:** 54 files, ~170k tokens

## Architecture

```
User Input
    ↓
┌─────────────────────────────────┐
│  CLI / Library API / REST        │  (src/doc2md/cli + api)
└──────────────┬──────────────────┘
               ↓
         ┌──────────────┐
         │  Core Router │  (src/doc2md/core/router.py)
         └──────┬───────┘
    ┌────────────┼────────────┐
    ↓            ↓            ↓
 Format    Confidence     Engine Selection
 Detection  Evaluation
    │            │            │
    └────────────┼────────────┘
                 ↓
    ┌────────────────────────────┐
    │  Three-Engine Fallback     │  (src/doc2md/engines/)
    ├────────────────────────────┤
    │ 1. MarkItDown              │  DOCX/XLSX, CPU-only, fast
    │ 2. Docling                 │  Complex PDFs, layout-aware
    │ 3. MinerU                  │  Scanned PDFs, OCR, formulas
    └────────────┬───────────────┘
                 ↓
    ┌────────────────────────────┐
    │  Unified IR (Blocks)       │  (src/doc2md/core/ir.py)
    └────────────┬───────────────┘
                 ↓
    ┌────────────────────────────┐
    │  Post-processor            │  (src/doc2md/core/postprocessor.py)
    └────────────┬───────────────┘
                 ↓
    ┌────────────┴────────────────┐
    │  Output Formats            │
    ├────────────────────────────┤
    │ • .md (base64 images)      │
    │ • .md + _assets/ (bundle)  │
    │ • .json (RAG chunks)       │
    └────────────────────────────┘
```

## Module Breakdown

### `src/doc2md/core/`

Core logic shared across all interfaces.

| Module | Purpose | Key Classes/Functions |
|--------|---------|----------------------|
| `router.py` | Engine selection + fallback orchestration | `Router` (routes files to engines, handles confidence fallback) |
| `format_detection.py` | Content-type inference from file headers/extensions | `detect_format()` |
| `ir.py` | Unified block IR (heading, paragraph, table, image, etc.) | `Block`, `Document`, `BlockType` enum |
| `postprocessor.py` | Format-specific output generation | `Postprocessor` (markdown, bundle, JSON/RAG chunks) |

### `src/doc2md/engines/`

Three specialized adapters + shared utilities.

| Module | Engine | License | Best For |
|--------|--------|---------|----------|
| `markitdown_adapter.py` | MarkItDown (Microsoft) | MIT | DOCX, XLSX, PPTX, HTML |
| `docling_adapter.py` | Docling (IBM) | Apache 2.0 | Complex PDFs, tables |
| `mineru_adapter.py` | MinerU | Apache 2.0 | Scanned PDFs, OCR, formulas |
| `base.py` | `Engine` abstract base | — | Common interface, error handling |
| `markdown_parser.py` | Markdown → IR converter | — | Docling output parsing |

All adapters return normalized `ir.Document` objects.

### `src/doc2md/cli/`

Command-line interface (Typer-based).

| Command | Purpose |
|---------|---------|
| `convert` | Single file / batch conversion |
| `inspect` | Analyze file without converting (format detection, engine choice) |
| `info` | Router + engine status, confidence threshold |
| `serve` | REST API via `doc2md serve --host 0.0.0.0 --port 8000` |

Entry point: `src/doc2md/cli/main.py` → `src/doc2md/__init__.py` CLI group.

### `src/doc2md/api/`

FastAPI REST service (async, multi-endpoint, job queue).

| Module | Purpose |
|--------|---------|
| `app.py` | FastAPI app factory + lifespan events |
| `settings.py` | Pydantic-Settings config (env: `DOC2MD_API_*`) |
| `conversion_service.py` | Sync + async job execution, file handling |
| `job_store.py` | In-memory job state management (Protocol-based for Redis swap) |
| `routes/*.py` | Endpoint handlers (sync, async, jobs, health) |
| `schemas.py` | Request/response Pydantic models |
| `middleware.py` | Request ID tracking, error formatting |
| `dependencies.py` | FastAPI dependency injection (auth, settings, store) |

**Endpoints:**
- `POST /v1/convert` — sync, ≤ 10 MB, 30s timeout
- `POST /v1/convert/async` — async, ≤ 500 MB, returns `job_id`
- `GET /v1/jobs/{job_id}` — poll job status
- `GET /v1/jobs/{job_id}/result` — download result
- `GET /v1/health`, `/v1/ready`, `/v1/engines`
- `GET /docs` — OpenAPI UI

### `src/doc2md/utils/`

Utilities shared across modules.

| Module | Purpose |
|--------|---------|
| `config.py` | CLI config file parsing (TOML → defaults) |
| `logging.py` | Structured JSON logger setup |
| `errors.py` | Custom exception hierarchy |

### `src/doc2md/api_lib.py`

Main public API exported to library users.

```python
from doc2md import convert, inspect_file

# Library usage
md = convert("document.pdf", format="md", engine="auto")
metadata = inspect_file("document.pdf")
```

## Data Flow Examples

### CLI Single-File Convert

```
doc2md convert input.pdf -o output.md -f md
    ↓
cli/commands/convert_cmd.py → api_lib.convert()
    ↓
Router.convert() → format_detection → engine selection
    ↓
MarkItDown|Docling|MinerU.convert() → ir.Document
    ↓
Postprocessor.to_markdown() → output file
```

### REST API Async Job

```
POST /v1/convert/async (500 MB PDF)
    ↓
conversion_service.prepare_async_job() → save to disk, create job record
    ↓
Return 202 Accepted + {job_id}
    ↓
GET /v1/jobs/{job_id}  (polls)
    ↓
BackgroundTask runs Router.convert() → update job status
    ↓
GET /v1/jobs/{job_id}/result
    ↓
Stream result file + cleanup
```

## Testing

**Test Structure:**
- `tests/unit/` — Isolated engine + module tests
- `tests/integration/` — End-to-end CLI / API routes
- `tests/fixtures/` — Corpus of DOCX, XLSX, PDFs (digital + scanned)

**Coverage:** 88%+ (Phase 09-10 gates)

**Run:**
```bash
uv run pytest                    # all
uv run pytest tests/unit -v      # unit only
uv run pytest --cov=src          # with coverage
```

## Deployment

### Docker Images

- **CPU:** `doc2md:cpu-latest` (~500 MB) — DOCX/XLSX/digital PDFs
- **GPU:** `doc2md:gpu-latest` (~5 GB) — includes MinerU, CUDA runtime

### REST API Stack

- `docker/api/Dockerfile.api` — API image (extends base, adds uvicorn)
- `docker/api/compose.prod.yml` — API + nginx + workdir volume
- `docker/api/compose.dev.yml` — dev mode with hot reload
- `docker/api/nginx.conf` — reverse proxy, rate limiting, TLS-ready

**Quick Start:**
```bash
cp docker/api/.env.example docker/api/.env
docker compose -f docker/api/compose.prod.yml up -d
./scripts/smoke-test-api.sh sample.docx
```

See `docs/deployment-guide.md` for full ops guide.

## Configuration

### Environment Variables

**Core (all modes):**
- `DOC2MD_LOG_LEVEL` — DEBUG/INFO/WARNING/ERROR
- `DOC2MD_CONFIDENCE_THRESHOLD` — fallback trigger (default 0.7)
- `DOC2MD_DEFAULT_FORMAT` — md/bundle/json

**API-specific:**
- `DOC2MD_API_KEY` — optional request auth
- `DOC2MD_API_WORKDIR` — job storage (default `/var/lib/doc2md`)
- `DOC2MD_API_MAX_SYNC_UPLOAD_BYTES` — 10 MB default
- `DOC2MD_API_MAX_ASYNC_UPLOAD_BYTES` — 500 MB default
- `DOC2MD_API_SYNC_TIMEOUT_SECONDS` — 30s default
- `DOC2MD_API_JOB_TTL_SECONDS` — 24h default

See `src/doc2md/api/settings.py` and `docker/api/.env.example` for full list.

## Dependencies

### Core
- `python-multipart` — file upload handling
- `pydantic` — validation + settings
- `typer` — CLI framework
- `docx` (python-docx) — DOCX parsing
- `openpyxl` — XLSX parsing

### Engines
- `markitdown` — Microsoft Office converter
- `docling` — IBM PDF layout analyzer
- `mineru` — OCR + MinerU from Hugging Face

### API
- `fastapi` — REST framework
- `uvicorn` — ASGI server
- `tini` — PID 1 wrapper (graceful shutdown)

### Dev
- `pytest` — testing
- `ruff` — linting
- `mypy` — type checking
- `uv` — package manager

## Key Design Decisions

1. **Three Engines:** Each has specific strengths (Office native, PDF layout, OCR). Router picks based on format detection + confidence thresholds.
2. **Unified IR:** All engines normalize to `ir.Block` + `ir.Document` for format-agnostic post-processing.
3. **Confidence-Driven Fallback:** If engine score < threshold, router auto-retries with next engine.
4. **Single-Instance API:** In-memory job store by default; Redis swap via env var (post-v1.0).
5. **Non-Root Container:** API image runs as `doc2md` user (uid created at build). Workdir mode `0o700` for security.
6. **Graceful Shutdown:** `tini` forwards SIGTERM, lifespan sweeper cancels cleanly, in-flight requests drain.

## Error Handling

- **Engine Errors:** Caught, logged, confidence set to 0 → fallback to next engine
- **Format Detection:** Returns "unknown" on ambiguous files → tries all engines in order
- **File Too Large:** Sync endpoint rejects > 10 MB, CLI suggests `--workers` parallelism
- **API Auth:** `X-API-Key` constant-time comparison; 401 if missing/wrong
- **Job Cleanup:** Background sweeper removes terminal jobs > 24h old (configurable)

## Future Extensions (Backlog)

- Redis JobStore for multi-instance scaling
- Prometheus metrics endpoint
- Per-IP rate limiting at API level (nginx does 10 r/s today)
- GPU-specific API image variant
- Helm chart for k8s deployments
- Web UI for drag-drop conversion
- Webhook callbacks for async job completion

## Project Links

- **Plan:** [`plans/20260429-doc2md-smart-router/plan.md`](../plans/20260429-doc2md-smart-router/plan.md)
- **Deployment Guide:** [`docs/deployment-guide.md`](./deployment-guide.md)
- **Benchmarks:** [`docs/benchmarks-tier-2.md`](./benchmarks-tier-2.md)
- **Tests:** `tests/` directory (unit, integration, fixtures)
