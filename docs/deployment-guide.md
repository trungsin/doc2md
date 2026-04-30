# doc2md Deployment Guide

## Image Variants

| Image | Size | Use Case |
|---|---|---|
| `ghcr.io/<repo>/doc2md:cpu-latest` | ~500 MB | Office files, digital PDFs, dev/CI |
| `ghcr.io/<repo>/doc2md:gpu-latest` | ~5 GB | Scanned PDFs (Vietnamese OCR), formula extraction |

Tags: `cpu-{version}` / `gpu-{version}` (semver) and `cpu-latest` / `gpu-latest`.

## Choosing CPU vs GPU

- Pick **CPU** when you only handle DOCX / XLSX / digital PDFs and don't need OCR or LaTeX equation extraction.
- Pick **GPU** when you process scanned PDFs (no text layer), Vietnamese diacritics OCR, or math-heavy academic PDFs.
- GPU image runs on CPU too (just slower); CPU image cannot run MinerU.

## Quickstart

### CPU

```bash
docker pull ghcr.io/<repo>/doc2md:cpu-latest
docker run --rm \
    -v "$PWD/inputs:/data/in" \
    -v "$PWD/outputs:/data/out" \
    ghcr.io/<repo>/doc2md:cpu-latest \
    convert /data/in -o /data/out -f md
```

### GPU (NVIDIA host driver required)

```bash
docker pull ghcr.io/<repo>/doc2md:gpu-latest
docker run --rm --gpus all \
    -v "$PWD/inputs:/data/in" \
    -v "$PWD/outputs:/data/out" \
    ghcr.io/<repo>/doc2md:gpu-latest \
    convert /data/in/scan.pdf -o /data/out --engine mineru
```

Force CPU-only path even on a GPU host: `--no-gpu`.

## Compose

`docker/compose.yml` ships two profiles:

```bash
# CPU
docker compose --profile cpu run --rm doc2md-cpu convert /data/in -o /data/out

# GPU (named volumes persist Hugging Face + MinerU model caches across runs)
docker compose --profile gpu run --rm doc2md-gpu convert /data/in -o /data/out
```

> **Note:** GPU reservations require the Compose Spec (`docker compose` v2). The
> legacy `docker-compose` v1 binary ignores `deploy.resources.reservations` and
> will run the container without GPU access. Upgrade Docker Desktop or install
> the Compose v2 plugin: <https://docs.docker.com/compose/install/>.

## Host Requirements

- **CPU image:** Docker 24+, ~1 GB free RAM per worker.
- **GPU image:**
  - NVIDIA driver ≥ 535 (CUDA 12.4 runtime)
  - `nvidia-container-toolkit` installed and `docker info | grep nvidia` shows the runtime
  - 8 GB GPU memory recommended (4 GB works for small documents)
  - 10+ GB free disk for model caches on first run

## Environment Variables

| Var | Default | Purpose |
|---|---|---|
| `DOC2MD_LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `DOC2MD_CONFIDENCE_THRESHOLD` | `0.7` | Below this, router tries the next engine |
| `DOC2MD_DEFAULT_FORMAT` | `md` | Default `--format` for batch runs |
| `HF_HOME` | `/home/doc2md/.cache/huggingface` | Hugging Face cache (Docling weights) |
| `MINERU_HOME` | `/home/doc2md/.cache/mineru` | MinerU model cache |

## Volumes

- `/data/in` — read-only inputs (mount with `:ro` in production)
- `/data/out` — write target for `.md`, bundles, and JSON
- `/home/doc2md/.cache/huggingface` — persist between runs to avoid re-downloads
- `/home/doc2md/.cache/mineru` — same, MinerU-side

## Health Check

```bash
docker run --rm <image> doc2md engines  # exits 0 if router/registry healthy
```

The Dockerfile bakes a `HEALTHCHECK` that runs the same command every 30s.

## Offline / Air-gapped

1. On a machine with internet, run the GPU image once with a target document — model files land in `~/.cache/huggingface` and `~/.cache/mineru`.
2. Mount those caches as volumes when running offline; pre-warm via `docker run -v ... -e HF_HUB_OFFLINE=1`.
3. Pin the image digest in production (`@sha256:...`) so cache layout matches.

## Sizing & Scaling

- **Single shot:** one container per request via `docker run --rm`.
- **Service mode:** start the FastAPI service (see "REST API Service" below) and run a single replica today; multiple replicas need the deferred shared `JobStore` (see "Scaling beyond one instance").
- **Batch:** mount a directory and call `convert` with `-w` (worker count). MinerU is GPU-bound — keep workers ≤ GPU count.

## REST API Service

The API ships as a separate image (`doc2md:api`, built from `docker/api/Dockerfile.api`) plus a compose stack with nginx in front. Default deploy is **single-instance**: one API container, one nginx, one shared persistent workdir volume.

### Quickstart

```bash
cp docker/api/.env.example docker/api/.env
# edit docker/api/.env — at minimum set DOC2MD_API_KEY in production
docker compose -f docker/api/compose.prod.yml --env-file docker/api/.env up -d
```

After the healthchecks turn green:

```bash
./scripts/smoke-test-api.sh path/to/sample.docx
# or with auth + remote:
BASE_URL=https://doc2md.example.com API_KEY=secret \
    ./scripts/smoke-test-api.sh sample.docx
```

### Endpoints

| Method | Path | Notes |
|---|---|---|
| `POST` | `/v1/convert` | Sync. md only. ≤ `MAX_SYNC_UPLOAD_BYTES`. |
| `POST` | `/v1/convert/async` | Async. md / bundle / json. ≤ `MAX_ASYNC_UPLOAD_BYTES`. |
| `GET` | `/v1/jobs/{id}` | Job status. |
| `GET` | `/v1/jobs/{id}/result` | Stream the artifact. 410 once swept. |
| `GET` | `/v1/health` | Liveness. Bypasses auth. |
| `GET` | `/v1/ready` | Engines registered. |
| `GET` | `/v1/engines` | Per-engine capabilities. |
| `GET` | `/docs` | OpenAPI UI. |

All errors return `{"detail": "...", "request_id": "..."}` and echo `X-Request-ID`.

### API Environment Variables

| Var | Default | Purpose |
|---|---|---|
| `DOC2MD_API_KEY` | _(unset)_ | If set, all `/v1/*` except `/health` require `X-API-Key`. Constant-time compared. |
| `DOC2MD_API_WORKDIR` | `/var/lib/doc2md` | Per-job uploads + result tree. Mode `0o700` enforced. |
| `DOC2MD_API_MAX_SYNC_UPLOAD_BYTES` | `10485760` (10 MB) | Sync endpoint cap. |
| `DOC2MD_API_MAX_ASYNC_UPLOAD_BYTES` | `524288000` (500 MB) | Async endpoint cap. |
| `DOC2MD_API_SYNC_TIMEOUT_SECONDS` | `30` | Sync endpoint hard wall. Past this → 504, retry via async. |
| `DOC2MD_API_JOB_TTL_SECONDS` | `86400` (24 h) | Terminal jobs older than this are swept (record + on-disk artifacts). |
| `DOC2MD_API_CLEANUP_INTERVAL_SECONDS` | `300` | How often the in-process sweeper runs. |

### Edge Hardening (nginx)

`docker/api/nginx.conf` does the work the FastAPI process intentionally skips:

- TLS termination (TLS server block is template — uncomment and mount cert/key)
- Per-IP rate limit (10 r/s sustained, burst 30) — primary protection layer until app-side limits exist
- 600 MB absolute body cap (still well above the app's own 413 wall)
- Edge 400 on path-traversal patterns in URLs
- `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` injected on responses
- JSON access log to stdout, propagating `$request_id` so app + edge logs cross-reference

### Scaling beyond one instance

The default `JobStore` is in-memory (process-local). Running multiple uvicorn workers — or multiple replicas — splits async jobs across processes; clients polling for a `job_id` will hit the wrong worker and see 404.

What this rules out today:
- `--workers > 1` for `doc2md serve`
- More than one `api` replica in compose / k8s
- Survival across restarts (terminal jobs purged on shutdown anyway, but in-flight ones are lost)

How to scale (post-v1.0): implement `JobStore` against Redis (record JSON keyed by `job:{id}`, EXPIRE `JOB_TTL_SECONDS`) and select via env (`DOC2MD_API_JOB_STORE=redis`). The Protocol seam in `src/doc2md/api/job_store.py` is designed for this swap — call sites use only `JobStore` methods.

### Production Checklist

- [ ] Set `DOC2MD_API_KEY` (long random string)
- [ ] Mount real TLS cert/key, uncomment the `server { listen 443 ssl ... }` block
- [ ] Restrict ingress at the firewall to ports 443 (and 80 only if you redirect)
- [ ] Pin image digest, not `:latest`
- [ ] Run `./scripts/smoke-test-api.sh` against the live URL post-deploy
- [ ] Mount `api-workdir` to fast SSD storage (uploads + results live here briefly)
- [ ] Set log shipping for stdout (compose driver: `json-file` rotation + Loki/CloudWatch sink)
- [ ] Plan a cutover for shared JobStore before you need >1 replica

### Graceful shutdown

`tini` in the API image forwards SIGTERM. The lifespan sweeper task is cancelled cleanly, in-flight requests drain, and uvicorn returns. Compose's default 10 s grace is too short for 30 s sync conversions — set `stop_grace_period: 60s` if you raise `SYNC_TIMEOUT_SECONDS`.

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| `nvidia-smi: command not found` in container | Toolkit missing on host | Install `nvidia-container-toolkit` and restart Docker |
| MinerU OOM | GPU < 4 GB or document large | Use `--no-gpu` to fall back to Docling |
| Confidence < threshold across all engines | Document corrupt or unsupported | Inspect with `doc2md inspect <file>` |
| Cold start > 10s | First-run model download | Pre-warm cache volumes (see Offline) |

## Security

- Container runs as non-root user `doc2md` (uid created at build time).
- No outbound network is required at runtime once model caches are warm.
- Mount inputs read-only; outputs to a dedicated volume to prevent escape.
