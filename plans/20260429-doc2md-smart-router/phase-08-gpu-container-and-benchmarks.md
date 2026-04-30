---
phase: 8
title: "GPU Container and Benchmarks"
status: completed
priority: P2
effort: "3d"
dependencies: [7]
tier: 2
---

# Phase 08: GPU Container and Benchmarks

## Overview
Build production-grade Docker images (CPU slim + GPU full) and a reproducible benchmark suite comparing engines across the fixture corpus.

## Requirements
- **Functional:** Two Docker images: `doc2md:cpu` (~500MB), `doc2md:gpu` (~5GB with models). Benchmark CLI script outputs per-engine quality + speed table.
- **Non-functional:** Container startup < 10s. Benchmark idempotent and committable.

## Container Strategy

```
docker/
├── Dockerfile.cpu          # python:3.11-slim, only markitdown + docling-cpu
├── Dockerfile.gpu          # nvidia/cuda:12.x base, full engine set + pre-cached models
└── compose.yml             # for local dev with volume mounts
```

Tags:
- `doc2md:cpu-{version}` — slim, no GPU deps
- `doc2md:gpu-{version}` — CUDA 12.x, models pre-cached
- `doc2md:cpu-latest`, `doc2md:gpu-latest`

## Related Code Files
- Create: `docker/Dockerfile.cpu`
- Create: `docker/Dockerfile.gpu`
- Create: `docker/compose.yml`
- Create: `docker/entrypoint.sh`
- Create: `scripts/benchmark.py` — runs all fixtures × all engines → markdown report
- Create: `docs/benchmarks-tier-2.md`
- Create: `.github/workflows/release.yml` (Docker build + push on tag)

## Implementation Steps
1. **Dockerfile.cpu:**
   - Base `python:3.11-slim`
   - `apt-get install libmagic1 poppler-utils`
   - `uv sync --extra core --extra engines-cpu`
   - Strip torch CUDA, use CPU-only torch wheel
2. **Dockerfile.gpu:**
   - Base `nvidia/cuda:12.4.1-runtime-ubuntu22.04`
   - Install Python 3.11 + uv
   - `uv sync --extra core --extra engines --extra gpu`
   - Pre-cache Docling + MinerU models in build (RUN python -c "...warmup...")
   - Multi-stage build: builder (heavy) → runtime (lean)
3. **compose.yml:**
   - GPU service with `deploy.resources.reservations.devices` for NVIDIA
   - Volume mount `./inputs:/data/in`, `./outputs:/data/out`
   - Healthcheck: `doc2md engines`
4. **Benchmark suite** (`scripts/benchmark.py`):
   - Iterate over `tests/fixtures/` × engines
   - For each: time conversion, capture confidence, output to `benchmarks/results-{date}.json`
   - Generate markdown report with comparison table
   - Quality scoring: structural metrics (heading count, table preservation) — defer subjective quality to manual review notes
5. **CI release pipeline:**
   - On git tag `v*`: build both images, push to GHCR
   - Multi-arch: `linux/amd64` + `linux/arm64` (CPU only; GPU amd64 only)
6. **Documentation:**
   - `docs/deployment-guide.md` — pull image, GPU vs CPU choice, env vars
   - `docs/benchmarks-tier-2.md` — embedded results table

## Success Criteria
- [ ] `docker run doc2md:cpu convert /data/in/test.docx -o /data/out` works
- [ ] `docker run --gpus all doc2md:gpu convert scan.pdf -o /data/out --engine mineru` works
- [ ] Benchmark script produces deterministic comparison (run twice → same metrics structure)
- [ ] Image sizes: CPU < 600MB, GPU < 6GB
- [ ] Cold container start < 10s

## Risk Assessment
- **CUDA version mismatch:** lock CUDA 12.4 base, document host driver requirement
- **Docling/MinerU model licenses:** verify redistributable in image; if not, download at first run
- **Build time:** GPU image 20-30min — use BuildKit cache + GHA cache
- **GHCR storage cost:** large GPU images; prune old tags via workflow

## Tier 2 Exit Criteria
- [ ] Benchmark report demonstrates each engine's strengths
- [ ] Quality regressions caught by benchmark (CI runs benchmark weekly)
- [ ] Production image deployable
