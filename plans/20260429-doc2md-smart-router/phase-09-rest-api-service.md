---
phase: 9
title: "REST API Service"
status: completed
priority: P2
effort: "4d"
dependencies: [8]
tier: 3
---

# Phase 09: REST API Service

## Overview
Wrap Library API in FastAPI service with file upload, async job queue for large files, and OpenAPI auto-doc.

## Requirements
- **Functional:** Upload file → job ID → poll/webhook for result → download. Streaming for small files. Async for large.
- **Non-functional:** Concurrent uploads (≥ 10 simultaneous), graceful shutdown, structured error responses.

## API Surface

```
POST /v1/convert                 # sync, small file (< 10MB), returns markdown directly
POST /v1/convert/async           # async, returns job_id
GET  /v1/jobs/{job_id}           # poll status
GET  /v1/jobs/{job_id}/result    # download zip bundle / .md / .json
GET  /v1/engines                 # list available
GET  /v1/health                  # liveness
GET  /v1/ready                   # readiness (checks engine load)
```

## Architecture

```
FastAPI (uvicorn workers=4)
   ├── Sync endpoint → Router.convert (blocking, < 30s timeout)
   ├── Async endpoint → enqueue → return job_id
   └── Job worker: BackgroundTasks (default) | Celery (large scale)
        └── State: in-memory dict (default) | Redis (production)
```

**Decision (resolved):**
- Default deployment: FastAPI BackgroundTasks + in-memory state (single-instance)
- Optional: Celery + Redis backend via env vars (multi-instance / persistence)

## Related Code Files
- Create: `src/doc2md/api/app.py` (FastAPI factory)
- Create: `src/doc2md/api/routes/convert.py`
- Create: `src/doc2md/api/routes/jobs.py`
- Create: `src/doc2md/api/routes/health.py`
- Create: `src/doc2md/api/jobs/store.py` (abstract job store + in-memory + Redis impls)
- Create: `src/doc2md/api/middleware.py` (request ID, error handler)
- Create: `src/doc2md/api/schemas.py` (request/response Pydantic)
- Create: `tests/api/test_*.py` (httpx async client)
- Modify: `pyproject.toml` (add `api` extra: fastapi, uvicorn, python-multipart)

## Implementation Steps
1. **FastAPI app factory** with config injection
2. **Sync convert endpoint:**
   - Multipart file upload, size limit configurable (default 10MB)
   - Reject if `> max_sync_size` → instruct to use async
   - Response: `{markdown, format, engine, confidence, duration_ms}` or zip bundle
3. **Async convert endpoint:**
   - Save upload to tmp, enqueue job
   - Return `202 Accepted` + `{job_id, status_url}`
4. **Job store abstraction:**
   - `JobStore` Protocol: `create`, `get`, `update_status`, `set_result`, `cleanup_expired`
   - In-memory impl: dict + asyncio.Lock + TTL
   - Redis impl: keys `job:{id}` JSON, EXPIRE 24h
5. **Worker:**
   - BackgroundTasks runs `convert()` in threadpool (engines are CPU/GPU bound, not asyncio-friendly)
   - Capture exceptions → status `failed` with error detail
6. **Result download:**
   - Stream zip if bundle, raw md if pure
   - Set `Content-Disposition: attachment; filename={original}.{ext}`
   - Cleanup tmp after download or TTL
7. **Auth (basic):**
   - Optional `X-API-Key` header check via env var
   - Defer OAuth/JWT to future phase
8. **Rate limiting:** `slowapi` middleware, configurable per-IP per-minute
9. **OpenAPI:** ensure all endpoints documented; expose at `/docs`

## Success Criteria
- [x] Sync endpoint converts 1MB DOCX in < 5s end-to-end (asyncio.to_thread + 30s budget)
- [x] Async endpoint returns 202 + job_id immediately; status transitions pending→running→completed/failed
- [ ] 10 concurrent uploads handled without crash (deferred to Phase 10 load test; functional path verified single-request)
- [x] Health check at `/v1/health`; readiness at `/v1/ready` reports engine names
- [x] OpenAPI docs at `/docs` (FastAPI auto)
- [x] X-API-Key auth gate (optional, constant-time compare)
- [x] Per-job disk cleanup via lifespan sweeper + sync-route try/finally

## Phase 09 Outcome
- 182 unit tests + 14 integration tests passing, 88.35% coverage
- Reviewer pass: 0 critical, 0 high (3 deferred backlog items), 1 medium, 3 low
- Backlog → Phase 10: Redis JobStore, concurrency load test, per-IP rate limit, orphan pending/running cleanup

## Risk Assessment
- **Engine model loading on first request:** preload in lifespan event to avoid first-request latency spike
- **GIL contention with CPU-bound engines:** use `run_in_executor` with ProcessPoolExecutor option for CPU
- **Disk fill from tmp uploads:** TTL cleanup background task (24h) + emergency disk-watermark check
- **Large file streaming:** use `StreamingResponse` not `FileResponse` for > 50MB

## Open Question (resolve)
- Web UI: skip per brainstorm. If needed later, add static `/ui/` mount serving simple HTML upload form. Not in scope.
