---
title: "doc2md - Smart Router Multi-Engine Converter"
status: completed
priority: P1
created: 2026-04-29
completed: 2026-04-30
owner: sin.letrung@gmail.com
source: skill
tier: 3-rollout
estimated_effort: 6 weeks (1 dev fulltime)
blockedBy: []
blocks: []
---

# doc2md — Smart Router Multi-Engine Converter

## Goal

Build unified Python tool converting **Word/Excel/PDF → Markdown** for LLM/RAG, KB migration, archival, editing. Multi-engine smart router (MarkItDown + Docling + MinerU) with phased rollout: CLI/Library → Quality → REST API.

## Context Links

- Brainstorm summary: [`plans/reports/20260429-doc2md-brainstorm-summary.md`](../reports/20260429-doc2md-brainstorm-summary.md)
- OSS landscape research: [`plans/research/doc-to-md-oss-landscape.md`](../research/doc-to-md-oss-landscape.md)

## Architecture

```
CLI / Library / REST → Core API → Router → {MarkItDown | Docling | MinerU}
                                    │            │
                          format detection   confidence fallback
                                                 │
                              Post-processor → {.md | .md+assets | .json}
```

## Tech Stack

- Python 3.11+, uv packaging
- Engines: MarkItDown (MIT), Docling (Apache 2.0), MinerU (Apache 2.0)
- CLI: Typer · API: FastAPI · Container: Docker GPU (CUDA / Apple MPS)

## Phases

| # | Phase | Tier | Status | Effort |
|---|---|---|---|---|
| 01 | [Setup and Scaffolding](./phase-01-setup-and-scaffolding.md) | 1 | ✅ completed | 2d |
| 02 | [Engine Adapters and IR](./phase-02-engine-adapters-and-ir.md) | 1 | ✅ completed | 4d |
| 03 | [Router and Format Detection](./phase-03-router-and-format-detection.md) | 1 | ✅ completed | 2d |
| 04 | [Post-processor and Output Formats](./phase-04-post-processor-and-output-formats.md) | 1 | ✅ completed | 3d |
| 05 | [CLI and Library API](./phase-05-cli-and-library-api.md) | 1 | ✅ completed | 2d |
| 06 | [Tests and Fixtures](./phase-06-tests-and-fixtures.md) | 1 | ✅ completed | 2d |
| 07 | [MinerU Adapter and Fallback](./phase-07-mineru-adapter-and-fallback.md) | 2 | ✅ completed | 4d |
| 08 | [GPU Container and Benchmarks](./phase-08-gpu-container-and-benchmarks.md) | 2 | ✅ completed | 3d |
| 09 | [REST API Service](./phase-09-rest-api-service.md) | 3 | ✅ completed | 4d |
| 10 | [Docker Deployment](./phase-10-docker-deployment.md) | 3 | ✅ completed | 3d |

## Tier Rollout

- **Tier 1 (Phases 01-06):** Core + CLI + Library — 3 weeks
- **Tier 2 (Phases 07-08):** MinerU + Quality — 1.5 weeks
- **Tier 3 (Phases 09-10):** REST API + Deployment — 1.5 weeks

## Critical Dependencies

- 01 → 02 → 03 → 04 → 05 → 06 (sequential within Tier 1)
- 06 → 07 → 08 (Tier 2 needs Tier 1 stable)
- 08 → 09 → 10 (Tier 3 last)

## Success Criteria

- 95%+ conversion success across mixed corpus (4 complexity levels)
- Vietnamese PDF scan OCR accuracy ≥ 90%
- DOCX/XLSX table preservation 100%
- Library import < 2s, CLI cold start < 5s

## Open Questions

- Async queue: Celery vs FastAPI BackgroundTasks (decide at Phase 09)
- Web UI necessity (skip if API sufficient)
- RAG chunking strategy (research at Phase 04)
- Formula output convention LaTeX (decide at Phase 04)
- GPU CI runners availability (validate at Phase 08)
