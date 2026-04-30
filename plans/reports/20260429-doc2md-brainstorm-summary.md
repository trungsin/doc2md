# doc2md — Brainstorm Summary

**Date:** 2026-04-29
**Owner:** sin.letrung@gmail.com
**Status:** Design approved, ready for `/ck:plan`

---

## 1. Problem Statement

Build a unified Vietnamese-friendly tool to convert **Word (DOCX), Excel (XLSX), PDF** → **Markdown** for:

- LLM/RAG ingestion
- Knowledge base / wiki migration
- Archival + full-text search
- Editing / authoring workflows

Inputs span full complexity: simple docs, complex PDFs (multi-column, tables), scanned PDFs (need OCR), DOCX/XLSX with embedded images + math formulas.

Deployment: CLI + Library + REST API (phased rollout).

---

## 2. Approaches Evaluated

| # | Approach | Verdict |
|---|---|---|
| A | Single engine (MarkItDown only) wrapper | **Rejected** — fails on PDF scan + complex layout, breaks RAG/archival use case |
| B | **Smart router (multi-engine)** | **CHOSEN** — covers full scope, quality matches proprietary baselines |
| C | Docling-first + MarkItDown fallback | Rejected — loses MinerU OCR quality on scanned docs; DOCX/XLSX degraded vs MarkItDown native |

---

## 3. Final Solution — Smart Router Architecture

```
┌──────┐    ┌──────────┐    ┌──────────┐
│ CLI  │───▶│          │    │          │
├──────┤    │ Core API │───▶│  Router  │
│ Lib  │───▶│ (Python) │    │          │
├──────┤    │          │    └────┬─────┘
│ REST │───▶│          │         │
└──────┘    └──────────┘         │
                                 ▼
              ┌─────────────────────────────────┐
              │  Engine Adapters (uniform IR)    │
              │  ┌────────────┬─────────┬──────┐ │
              │  │ MarkItDown │ Docling │MinerU│ │
              │  └────────────┴─────────┴──────┘ │
              └────────────┬────────────────────┘
                           ▼
              ┌────────────────────────────┐
              │  Post-processor             │
              │  - Normalize MD             │
              │  - Extract assets           │
              │  - Chunk + metadata for RAG │
              │  - Output formatter          │
              └─────┬────────┬──────────────┘
                    ▼        ▼        ▼
                  .md   .md+assets/  .json
```

### 3.1 Routing Logic

| Input | Primary engine | Fallback |
|---|---|---|
| DOCX, XLSX, PPTX, HTML | MarkItDown | Docling (if MarkItDown garbled) |
| PDF text-layer | Docling | MinerU (if confidence low) |
| PDF scan (no text) | MinerU (OCR) | Docling OCR |
| PDF có formula/equation | MinerU | Docling |

Detection heuristics:
- Magic bytes / extension
- PDF text density (PyMuPDF) → scan vs digital
- Formula presence (regex on extracted text)

### 3.2 Output Schema (configurable)

| Format | Use case | Structure |
|---|---|---|
| `.md` | Quick view, edit | Single markdown, base64 inline images |
| `.md + assets/` | Wiki, KB | `{name}.md` + `{name}_assets/{images,tables}/` |
| `.json` | RAG pipeline | `{chunks: [...], metadata: {bbox, page, confidence}, markdown}` |

User chọn format qua flag `--output-format md\|bundle\|json\|all`.

---

## 4. Tech Stack

| Layer | Choice | Rationale |
|---|---|---|
| Language | **Python 3.11+** | Bắt buộc — cả 3 engine đều Python-only |
| Engines | MarkItDown, Docling, MinerU | Lock minor versions vào `pyproject.toml` |
| CLI | **Typer** | Type-hint based, đẹp output, dễ test |
| Library | Standard Python package | `from doc2md import convert` |
| API (Phase 3) | **FastAPI** + uvicorn | Async, OpenAPI auto, file upload tốt |
| Packaging | **uv** + `pyproject.toml` | Nhanh, lockfile sạch |
| Container | **Docker** với GPU base image (NVIDIA CUDA hoặc PyTorch MPS for Apple Silicon) | Hybrid: CPU image cho dev, GPU image cho prod |
| Test | pytest + sample fixtures (curated DOCX/XLSX/PDF) | |

---

## 5. Phased Rollout

### Phase 1 — Core + CLI + Library (3 tuần)
- Engine adapters (MarkItDown, Docling)
- Router + format detection
- Post-processor (3 output schemas)
- CLI (Typer): `doc2md convert <input> --output-format <fmt>`
- Python library API
- Sample fixtures + smoke tests

### Phase 2 — MinerU + Quality (1.5 tuần)
- MinerU adapter (OCR scan, formula extraction)
- Confidence-based fallback logic
- GPU container variant
- Benchmark suite (so sánh quality cross-engine)

### Phase 3 — REST API + UI (1.5 tuần)
- FastAPI service (upload + convert + download)
- Async job queue (file lớn)
- Docker compose deployment
- Optional: simple web UI upload (nice-to-have)

**Total:** ~6 tuần (1 dev fulltime)

---

## 6. Risks & Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Docling/MinerU mới, dependency churn | Medium | Pin versions, CI test weekly với latest |
| GPU memory OOM cho file lớn | Medium | Stream theo trang, batch limit configurable |
| License compatibility | Low | All MIT/Apache 2.0 — clean cho commercial |
| Output schema drift giữa engines | Medium | Internal IR (intermediate representation) chuẩn hóa trước khi format |
| Python deps nặng (vài GB) | Low | Container image phân tier: slim (MarkItDown only) / full (all engines) |
| File scan tiếng Việt OCR sai | Medium | MinerU hỗ trợ 109 ngôn ngữ — test corpus VN sớm trong Phase 2 |

---

## 7. Success Metrics

- ✅ Convert thành công 95%+ corpus test (mix 4 độ phức tạp)
- ✅ PDF scan tiếng Việt accuracy ≥ 90% (so với ground truth)
- ✅ DOCX/XLSX preserve table structure 100%
- ✅ CLI < 5s startup time (cold)
- ✅ Library import < 2s (lazy load engines)
- ✅ Phase 1 ship trong 3 tuần

---

## 8. Open Questions (chưa quyết)

1. **Async job queue cho API:** dùng Celery/Redis hay just FastAPI BackgroundTasks? → quyết khi đến Phase 3
2. **Web UI:** có cần không? Có thể skip nếu API đủ → user xác nhận khi planning Phase 3
3. **Chunking strategy cho RAG output:** fixed-size, semantic, hay structure-aware (per heading)? → research thêm khi build post-processor
4. **Formula output:** LaTeX inline `$...$` hay block `$$...$$` mặc định? → khảo sát convention KB của user
5. **CI: GPU runners có sẵn không?** Nếu không, test GPU path bằng matrix selective
