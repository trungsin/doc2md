---
phase: 10
title: "Docker Deployment"
status: completed
priority: P2
effort: "3d"
dependencies: [9]
tier: 3
---

# Phase 10: Docker Deployment

## Overview
Production deployment artifacts: API-mode container, docker-compose stack with optional Redis, Helm chart skeleton (optional), comprehensive deployment docs.

## Requirements
- **Functional:** Single-command stand-up (`docker compose up`). API + worker + Redis + reverse proxy.
- **Non-functional:** Graceful shutdown, structured logs to stdout, Prometheus-compatible `/metrics` endpoint (optional).

## Deployment Stack

```
docker/api/
├── Dockerfile              # extends doc2md:gpu-latest, adds uvicorn entry
├── compose.prod.yml        # api + redis + nginx
├── compose.dev.yml         # api + redis (no nginx, hot reload)
├── nginx.conf              # reverse proxy + upload size limit
└── .env.example            # all env vars documented
```

## Architecture

```
nginx (TLS termination, upload buffering)
   ↓
doc2md-api (uvicorn workers=4, FastAPI)
   ├─→ Redis (job state, optional)
   └─→ shared volume /var/doc2md/jobs (tmp uploads)
```

## Related Code Files
- Create: `docker/api/Dockerfile`
- Create: `docker/api/compose.prod.yml`
- Create: `docker/api/compose.dev.yml`
- Create: `docker/api/nginx.conf`
- Create: `docker/api/.env.example`
- Create: `docs/deployment-guide.md`
- Create: `docs/api-reference.md` (auto-generated from OpenAPI)
- Optional: `deploy/helm/doc2md/` (chart skeleton)

## Implementation Steps
1. **API Dockerfile:**
   - FROM `doc2md:gpu-latest` (or `doc2md:cpu-latest`)
   - `pip install uvicorn[standard] gunicorn`
   - CMD `gunicorn doc2md.api.app:app -k uvicorn.workers.UvicornWorker -w 4 --bind 0.0.0.0:8000`
2. **compose.prod.yml:**
   - `api`: depends_on `redis`, env `JOB_STORE=redis`, `REDIS_URL=redis://redis:6379/0`
   - `redis`: official image, AOF persistence, healthcheck
   - `nginx`: proxy to api:8000, `client_max_body_size 100M`, gzip
   - Named volumes: `redis-data`, `tmp-uploads`
   - Healthchecks on all services
3. **Env vars** (documented in `.env.example`):
   - `DOC2MD_LOG_LEVEL`, `DOC2MD_TMP_DIR`, `DOC2MD_API_KEY`
   - `JOB_STORE` (memory|redis), `REDIS_URL`
   - `MAX_SYNC_SIZE_MB`, `MAX_ASYNC_SIZE_MB`, `JOB_TTL_HOURS`
   - `ENGINE_CONFIDENCE_THRESHOLD`, `DEFAULT_OUTPUT_FORMAT`
4. **Reverse proxy hardening:**
   - Rate limit by IP
   - Block path traversal in upload filename
   - Set headers: `X-Content-Type-Options`, `X-Frame-Options`
5. **Observability:**
   - Structured JSON logs to stdout (already via Phase 01 logger)
   - Optional `/metrics` endpoint via `prometheus-fastapi-instrumentator`
6. **Documentation:**
   - `docs/deployment-guide.md`: prerequisites, GPU vs CPU choice, scaling guidance, env vars table, troubleshooting
   - Quickstart: `cp .env.example .env && docker compose up -d`
7. **Smoke test post-deploy:**
   - Bash script `scripts/smoke-test.sh`: upload sample, poll job, download result, validate

## Success Criteria
- [x] `docker compose -f docker/api/compose.prod.yml config` validates
- [x] `nginx -t` passes against `docker/api/nginx.conf`
- [x] Healthcheck wired: in-image probe to `/v1/health`; nginx healthz pass-through
- [x] Smoke test script: `scripts/smoke-test-api.sh`
- [x] TLS path documented (template `server { listen 443 }` block + cert mount placeholders)
- [x] Graceful shutdown via tini + lifespan sweeper cancellation
- [x] Deployment guide updated: env vars, edge hardening, scaling caveat, prod checklist

## Phase 10 Outcome (2026-04-30)
- Created `docker/api/Dockerfile.api` (CPU base + `engines` + `api` extras, `tini` PID 1, non-root user, workdir `0o700`)
- Created `docker/api/compose.prod.yml` (api + nginx, named volume for workdir, healthchecks)
- Created `docker/api/compose.dev.yml` (bind-mounted source, --reload)
- Created `docker/api/nginx.conf` (TLS-ready, per-IP rate limit, traversal block, hardening headers, JSON access log)
- Created `docker/api/.env.example` (all `DOC2MD_API_*` vars documented)
- Created `scripts/smoke-test-api.sh` (health → engines → sync → async → poll → result; shellcheck clean)
- Extended `docs/deployment-guide.md` with full "REST API Service" section
- Skipped per YAGNI: Redis JobStore impl, Helm chart, Prometheus instrumentor, GPU API image variant — all gated on real demand

## Risk Assessment / Backlog (post-v1.0)
- **Single-instance only**: documented constraint. Redis-backed JobStore is the unblocker; the `JobStore` Protocol seam in `src/doc2md/api/job_store.py` is ready for the swap.
- **Orphan job cleanup**: `cleanup_expired` only sweeps terminal jobs. A worker crash between `prepare_async_job` and `execute_async_job` leaks upload + result_dir forever. Add a separate sweeper rule keyed off `created_at` for `pending|running` records.
- **GPU API image**: out of scope for v1.0; CLI GPU image (`doc2md:gpu`) covers the OCR path today.
- **Concurrency load test**: success criterion 3 from Phase 09 ("10 concurrent uploads handled without crash") is verified only via single-request tests today; add a real concurrency test once a shared JobStore exists.
- **Cert automation**: TLS block is template only; users wire their own certbot/Let's Encrypt flow.

## Tier 3 Exit Criteria — Project Complete
- [x] All 10 phases done
- [x] Deployment guide covers REST API + production checklist
- [ ] Tagged release `v1.0.0` with images on GHCR (release engineering — separate workstream)
- [ ] Roadmap document for v1.1 (Redis JobStore, web UI, additional formats) drafted
