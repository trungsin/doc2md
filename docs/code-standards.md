# Code Standards & Development Practices

This guide establishes patterns and expectations for contributors to doc2md.

## File Organization

### Python Module Layout

```
src/doc2md/
├── __init__.py          # public API exports (convert, inspect_file)
├── api_lib.py           # library-facing interface
├── cli/                 # command-line interface
│   ├── __init__.py
│   ├── main.py          # Typer app factory
│   └── commands/        # one file per command
├── core/                # business logic (router, IR, postprocessor)
│   ├── router.py        # engine selection + orchestration
│   ├── ir.py            # internal representation (blocks, document)
│   ├── format_detection.py
│   └── postprocessor.py
├── engines/             # engine adapters
│   ├── base.py          # Engine protocol/ABC
│   ├── markitdown_adapter.py
│   ├── docling_adapter.py
│   ├── mineru_adapter.py
│   └── markdown_parser.py
├── api/                 # REST API (FastAPI)
│   ├── app.py           # FastAPI factory + lifespan
│   ├── routes/          # one file per route group
│   ├── settings.py      # Pydantic env config
│   ├── job_store.py     # job state abstraction
│   ├── schemas.py       # Pydantic request/response
│   ├── middleware.py    # request ID, error formatting
│   ├── conversion_service.py # sync/async execution
│   └── dependencies.py  # FastAPI dependency injection
└── utils/               # cross-cutting utilities
    ├── logging.py       # structured JSON logger
    ├── config.py        # TOML config parsing
    └── errors.py        # custom exceptions
```

**Guidelines:**
- One logical concern per file; split files > 200 LOC
- Use kebab-case for filenames (e.g., `format_detection.py`, `markdown_parser.py`)
- Group related tests in `tests/{unit,integration}/test_{module}.py`

### Test Structure

```
tests/
├── unit/                # isolated, fast tests (no IO)
│   ├── test_router.py
│   ├── test_ir.py
│   ├── test_postprocessor.py
│   └── test_engines/
├── integration/         # end-to-end CLI + API tests
│   ├── test_cli_convert.py
│   ├── test_api_routes.py
│   └── test_api_async.py
└── fixtures/            # test documents (real corpus)
    ├── sample.docx
    ├── sample.pdf
    └── scanned-vn.pdf
```

## Code Quality

### Type Hints

**Required for public APIs; optional for internal utilities.**

```python
# ✓ Public function - full hints
def convert(
    file_path: str | Path,
    format: OutputFormat = OutputFormat.MARKDOWN,
    engine: str = "auto",
) -> str:
    """Convert document to markdown."""
    ...

# ✓ Internal helper - hints on signature, not body
def _normalize_heading(text: str) -> str:
    """Lowercase and trim whitespace."""
    ...

# ✓ Protocol for engine abstraction
class Engine(Protocol):
    def convert(self, file_path: Path) -> ir.Document: ...
```

**Check with `mypy`:**
```bash
uv run mypy src
```

### Linting

**Use `ruff` — no debates on style.**

```bash
uv run ruff check src              # lint
uv run ruff check --fix src        # auto-fix
uv run ruff format src             # format
```

**Line length:** 100 chars (ruff default)

### Documentation

**Docstrings on public functions; comment complex logic.**

```python
def prepare_async_job(
    file: UploadFile,
    settings: ApiSettings,
    store: JobStore,
) -> JobRecord:
    """Validate, save, and enqueue a conversion job.
    
    Args:
        file: Uploaded document.
        settings: API configuration (size limits, TTL).
        store: Job state backend.
    
    Returns:
        JobRecord with job_id and status = 'pending'.
    
    Raises:
        UploadTooLargeError: If file exceeds MAX_ASYNC_UPLOAD_BYTES.
    """
    # save to disk (tmp cleanup handled by lifespan sweeper or explicit 24h TTL)
    job = store.create(...)
    return job
```

**Class docstrings:**
```python
class Router:
    """Engine selection + confidence-driven fallback orchestrator.
    
    Routes files to the best engine based on format detection + confidence
    thresholds. If an engine's confidence score falls below the threshold,
    Router retries with the next engine (MinerU → Docling → MarkItDown).
    """
```

## Error Handling

### Custom Exceptions

Define in `src/doc2md/utils/errors.py`:

```python
class Doc2MdError(Exception):
    """Base exception for doc2md."""

class EngineError(Doc2MdError):
    """Engine conversion failed (wrapped)."""

class FormatNotSupportedError(Doc2MdError):
    """File format not recognized by any engine."""

class UploadTooLargeError(Doc2MdError):
    """File exceeds size limit for endpoint."""
```

**Usage:**
```python
try:
    result = engine.convert(file_path)
except Exception as e:
    logger.warning(f"Engine {engine.name} failed", exc_info=True)
    raise EngineError(f"Conversion failed: {e}") from e
```

### API Error Responses

All `/v1/*` errors return JSON:
```json
{
  "detail": "Human-readable message",
  "request_id": "uuid-string"
}
```

See `src/doc2md/api/middleware.py` for `ExceptionHandler`.

## Testing Patterns

### Unit Tests (no IO)

```python
def test_router_fallback_on_low_confidence(mocker):
    """Router retries next engine if confidence < threshold."""
    router = Router(confidence_threshold=0.8)
    
    # Mock engine returning low confidence
    mock_engine_1 = mocker.Mock()
    mock_engine_1.convert.return_value = ir.Document(
        blocks=[...], engine="docling", confidence=0.6
    )
    
    # Second engine succeeds
    mock_engine_2 = mocker.Mock()
    mock_engine_2.convert.return_value = ir.Document(
        blocks=[...], engine="mineru", confidence=0.9
    )
    
    # Router should use mineru
    result = router.convert(Path("doc.pdf"), engines=[mock_engine_1, mock_engine_2])
    assert result.engine == "mineru"
    assert result.confidence == 0.9
```

### Integration Tests (with fixtures)

```python
def test_cli_convert_docx(tmp_path):
    """CLI: doc2md convert sample.docx -o out.md -f md"""
    runner = CliRunner()
    result = runner.invoke(cli_main, [
        "convert",
        "tests/fixtures/sample.docx",
        "-o", str(tmp_path / "out.md"),
        "-f", "md"
    ])
    assert result.exit_code == 0
    assert (tmp_path / "out.md").read_text().startswith("# ")
```

### Async API Tests

```python
@pytest.mark.asyncio
async def test_sync_convert_endpoint(client, tmp_path):
    """POST /v1/convert with small DOCX returns 200 + markdown."""
    with open("tests/fixtures/sample.docx", "rb") as f:
        response = await client.post(
            "/v1/convert",
            files={"file": f},
            headers={"X-API-Key": "test-key"}
        )
    assert response.status_code == 200
    data = response.json()
    assert "markdown" in data
    assert data["engine"] in ["markitdown", "docling"]
```

**Fixture for API client:**
```python
@pytest.fixture
async def client():
    """TestClient with mock settings and job store."""
    from doc2md.api.app import create_app
    from doc2md.api.settings import ApiSettings
    
    app = create_app()
    app.state.settings = ApiSettings(api_key="test-key")
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
```

## Engine Adapter Contract

All engines must implement:

```python
class Engine(Protocol):
    """Abstract interface for document converters."""
    
    name: str  # "markitdown", "docling", "mineru"
    
    def convert(self, file_path: Path) -> ir.Document:
        """Convert file to unified IR.
        
        Returns:
            ir.Document with blocks, metadata, confidence, engine name.
        
        Raises:
            EngineError on conversion failure.
        """
        ...
```

**Implementation checklist:**
- [ ] Return `ir.Document` (never raw markdown/HTML)
- [ ] Set `confidence` score (0.0–1.0); 0.0 on complete failure
- [ ] Populate `engine` field (adapter name)
- [ ] Log warnings/errors; never raise uncaught exceptions
- [ ] Handle missing optional fields (e.g., table alt-text) gracefully

## Logging

Use `src/doc2md/utils/logging.py` — structured JSON to stdout:

```python
from doc2md.utils.logging import get_logger

logger = get_logger(__name__)

logger.info("Converting file", extra={"file": "doc.pdf", "engine": "mineru"})
logger.warning("Engine failed", exc_info=True)
logger.error("File corrupt", extra={"file_path": str(path)})
```

**Output format:**
```json
{"timestamp": "2026-04-30T07:30:00Z", "level": "INFO", "message": "Converting file", "file": "doc.pdf"}
```

**Levels:**
- `DEBUG` — Detailed flow (engine selection, block creation)
- `INFO` — Key events (file received, conversion done, job created)
- `WARNING` — Recoverable errors (engine failed, used fallback)
- `ERROR` — Unrecoverable errors (file corrupt, system issue)

## Configuration

### Environment Variables

Follow naming: `DOC2MD_{SCOPE}_{NAME}` (e.g., `DOC2MD_API_KEY`, `DOC2MD_LOG_LEVEL`).

**Define in:**
- `src/doc2md/utils/config.py` — CLI defaults from TOML
- `src/doc2md/api/settings.py` — API settings from env (Pydantic)

**Example:**
```python
# settings.py
from pydantic_settings import BaseSettings

class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DOC2MD_API_")
    
    api_key: str | None = None
    max_sync_upload_bytes: int = 10 * 1024 * 1024
```

### CLI Config (TOML)

`~/.config/doc2md/config.toml`:
```toml
[router]
confidence_threshold = 0.7

[output]
format = "md"
```

Parse with:
```python
from doc2md.utils.config import load_config
cfg = load_config()
```

## Security

### Input Validation

**File uploads:**
- Reject files > configured limit (`DOC2MD_API_MAX_SYNC_UPLOAD_BYTES`)
- Validate MIME type against file extension
- Store uploads in mode `0o700` (owner read/write only)
- Use secure temp cleanup (shutil.rmtree with `ignore_errors=False`)

**API auth:**
```python
def require_api_key(request: Request, settings: ApiSettings) -> None:
    if settings.api_key is None:
        return  # auth optional
    
    key = request.headers.get("X-API-Key")
    if key is None or not hmac.compare_digest(key, settings.api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
```

Use `hmac.compare_digest()` for constant-time comparison.

### Secrets

**Never commit:**
- `.env` files with `DOC2MD_API_KEY`
- Database credentials, API tokens
- TLS private keys

`.gitignore` already excludes `*.env` — verify with `git ls-files --cached | grep .env`.

## Performance Expectations

- **Library import:** < 2s (lazy-load heavy engines)
- **CLI cold start:** < 5s (including model download on first run)
- **Sync endpoint (1 MB DOCX):** < 5s end-to-end
- **Async job (100 MB PDF):** queued immediately, processes in background

**Profiling:**
```bash
uv run python -m cProfile -s cumtime -m doc2md convert input.pdf -o /tmp/out.md
```

## Pre-commit Checklist

Before creating a PR:

- [ ] `uv run ruff check --fix && uv run ruff format` — linting passes
- [ ] `uv run mypy src` — type checking passes
- [ ] `uv run pytest` — all tests pass (no skips)
- [ ] New public APIs have docstrings
- [ ] Error messages are clear (users can act)
- [ ] Complex logic has inline comments
- [ ] No debug print() statements
- [ ] No secrets in code or commit

## CI/CD

GitHub Actions run on every PR:
1. **Lint** — ruff check, mypy
2. **Test** — pytest with coverage (target: 85%+)
3. **Build** — Docker CPU/GPU images

No merging without green checkmarks.

## References

- **Testing:** pytest docs, `pytest-asyncio`, `pytest-mock`
- **Type hints:** PEP 484, mypy strict mode
- **Async:** FastAPI async patterns, `asyncio` best practices
- **API design:** FastAPI docs, OpenAPI 3.0 spec
- **Logging:** Python logging, JSON structured logs
