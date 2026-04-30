# doc2md v1.0 Shipped

**Date**: 2026-04-30 12:00
**Severity**: N/A — Release
**Component**: Multi-engine document converter (Word/Excel/PDF → Markdown)
**Status**: Completed

## Outcome

10-phase implementation (scaffolding → core → engines → CLI → API → deploy → tests → docs → plans → config) shipped end-to-end. All 182 unit + 14 integration tests passing. Both code reviews clean. Ready for production single-instance deployment.

## What Shipped

**Tier 1 (Core)**
- Smart router with format detection → MarkItDown/Docling adapters
- Intermediate Representation (IR) abstraction for multi-engine consistency
- Post-processor: Markdown + bundle + JSON output; RAG chunking (sliding window + semantic overlap)
- Typer CLI + library facade
- Fixture corpus: 4 complexity tiers (simple/moderate/complex/edge-case)
- 88.35% test coverage

**Tier 2 (Quality + GPU)**
- MinerU adapter: OCR 109 languages (Vietnamese included), LaTeX equation extraction
- Confidence-based fallback: routes to next engine if primary score below threshold
- CPU + GPU Docker images (base + production-ready)
- Benchmark suite with reproducibility (`--seed`, fixed hardware config)

**Tier 3 (Service + Deploy)**
- FastAPI sync/async endpoints: `/upload` (POST), `/jobs/{id}` (GET), `/jobs/{id}/artifact` (GET)
- X-API-Key auth (constant-time comparison, prevents timing attacks)
- InMemoryJobStore + Protocol seam (Redis deferred to v1.1)
- Lifespan sweeper: TTL cleanup on server startup/shutdown
- nginx reverse proxy: rate-limit (10r/s burst 30, status 429), path-traversal block, security headers
- docker-compose (dev/prod variants), smoke-test script, deployment guide

## Key Design Decisions

**Single-instance only at v1.0**
InMemoryJobStore is process-local. Protocol seam already in place for Redis migration. Trade-off: simpler ops, sufficient for MVP user base. Multi-replica tested in v1.1.

**Sync timeout → 504, async via FastAPI BackgroundTasks**
`asyncio.wait_for(asyncio.to_thread(...))` wraps blocking engines. Timeout triggers HTTP 504 (server too busy), signals client to retry. Rejected Celery/RabbitMQ as overkill; job tracking sufficient via JobStore polling.

**All errors carry `request_id`**
Added HTTPException handler so framework-raised errors (422 validation, 429 rate-limit) flow through `_error()` middleware. Enables distributed tracing without distributed tracing infrastructure (logs + `request_id` correlation in early deployments).

**nginx at edge, FastAPI as second guard**
Path-traversal block (`rewrite ^([^?]*)/(\.+/)(.*)$`) at nginx; also enforced in artifact download handler. Defence-in-depth, zero-trust principle.

## What Was Hard

**MinerU OCR cold-start latency**
First call to MinerU model initialization took ~12s. Solved with lazy-load in adapter init; benchmark suite pre-warms. Not surfaced in user flows because BackgroundTasks async.

**Confidence scoring across heterogeneous engines**
MarkItDown outputs text + metadata; Docling outputs structured elements + confidence scores; MinerU outputs layout + OCR confidence. Normalized to 0–1 by engine adapter. Threshold tuned on fixture corpus (set at 0.6 empirically).

**Protocol seam for JobStore**
Tempting to hardcode InMemoryJobStore. Protocol abstraction added complexity. Paid off: swapped in mock JobStore for testing, zero changes to API layer.

## What Surprised

Ruff + mypy + formatting cleaned on first pass. Expected at least one round of type-stub chasing. Explicit type hints + `strict` mode from day 1 saved enormous debugging debt.

## v1.1 Backlog (Seams Exist)

- Redis-backed JobStore + multi-replica deploy (Protocol in place)
- Real concurrency load test (10+ in-flight, current only sequential)
- Orphan pending/running cleanup (sweeper only handles terminal jobs)
- GPU API image variant
- Prometheus `/metrics`
- Helm chart, Web UI, OAuth, additional formats (PDF-to-LaTeX, etc.)

## Repo State

Repo uninitialised at finalize start. After user approval, `git init` + 11 conventional commits (scaffolding → core → engines → cli → api → deploy → tests → docs → plans → claude config → hook-log gitignore). Clean history. Commits not pushed.

## Status

**SHIPPED**. Single-instance ready. 88.35% coverage. Two code reviews passed clean. Deployment guide complete. Smoke test validates end-to-end flow. Ready to hand off to ops for staging validation.
