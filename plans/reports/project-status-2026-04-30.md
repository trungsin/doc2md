# doc2md Smart Router: Project Status — 2026-04-30

## Completed Phases (10 / 10)

**Tier 1 — Core + CLI + Library**
- ✅ Phase 01: Setup & Scaffolding
- ✅ Phase 02: Engine Adapters & IR
- ✅ Phase 03: Router & Format Detection
- ✅ Phase 04: Post-processor & Output Formats (md / bundle / json + RAG chunking)
- ✅ Phase 05: CLI & Library API (Typer commands + facade)
- ✅ Phase 06: Tests & Fixtures (88.35% coverage)

**Tier 2 — Quality + GPU**
- ✅ Phase 07: MinerU Adapter & Fallback (OCR + formula extraction)
- ✅ Phase 08: GPU Container & Benchmarks (CPU + GPU images, benchmark suite)

**Tier 3 — Service + Deploy**
- ✅ Phase 09: REST API Service — FastAPI sync/async, X-API-Key, in-memory job store, lifespan sweeper
- ✅ Phase 10: Docker Deployment — `doc2md:api` image, compose.prod/dev, nginx (rate-limit + traversal block + headers), smoke-test script, deployment guide

## Test / QA State

- 182 unit tests + 14 integration tests passing
- 88.35% coverage
- ruff + mypy + ruff-format clean
- code-reviewer Phase 09: DONE (0 critical, 0 high)
- code-reviewer Phase 10: DONE_WITH_CONCERNS — 0 must-fix; 2 nice-to-haves applied (`stop_grace_period: 45s`, `limit_req_status 429;`)

## Deferred to v1.1 Backlog

- Redis-backed `JobStore` (Protocol seam ready; in-memory fine for single-instance)
- Multi-replica deploy (blocked on Redis JobStore)
- Real concurrency load test (10+ in-flight, blocks on Redis)
- Orphan pending/running job cleanup (currently sweeper only handles terminal)
- GPU API image variant (CLI GPU image still covers OCR today)
- Prometheus `/metrics` instrumentation
- Helm chart
- Web UI / OAuth / additional output formats

## Cross-File Verification

All 10 phase files frontmatter `status: completed` matches plan.md table.
Inter-phase deps + research links resolve.
plan.md frontmatter: `status: completed`, `completed: 2026-04-30`.

## Outstanding Tier-3 Items (release engineering)

- [ ] Tagged release `v1.0.0` with images on GHCR
- [ ] v1.1 roadmap document drafted

These are release-engineering, not implementation; tracked separately.

---

**Status:** DONE
**Verdict:** v1.0 implementation complete. Ready for release engineering and v1.1 backlog grooming.
