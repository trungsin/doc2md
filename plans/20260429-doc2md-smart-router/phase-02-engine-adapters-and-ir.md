---
phase: 2
title: "Engine Adapters and IR"
status: completed
priority: P1
effort: "4d"
completed: 2026-04-29
dependencies: [1]
tier: 1
---

# Phase 02: Engine Adapters and IR

## Overview
Define internal Intermediate Representation (IR) and implement adapters for MarkItDown + Docling that normalize their outputs into IR.

## Requirements
- **Functional:** Each adapter accepts file path → returns `IRDocument`. Adapters interchangeable behind base interface.
- **Non-functional:** Lazy-load engine deps (import inside method) to keep cold start fast.

## Architecture

```python
# IR (intermediate representation)
class IRBlock(BaseModel):
    type: Literal["heading","paragraph","table","image","code","equation","list"]
    level: int | None
    content: str                 # markdown-flavored
    metadata: dict               # bbox, page, confidence
    assets: list[IRAsset] = []

class IRDocument(BaseModel):
    blocks: list[IRBlock]
    source_path: Path
    source_format: str
    engine: str
    confidence: float            # 0.0 - 1.0
    metadata: dict
```

```python
# Base adapter
class EngineAdapter(Protocol):
    name: str
    supported_formats: set[str]
    requires_gpu: bool

    def convert(self, path: Path, *, options: dict) -> IRDocument: ...
    def estimate_confidence(self, doc: IRDocument) -> float: ...
```

## Related Code Files
- Create: `src/doc2md/core/ir.py` (IRBlock, IRDocument, IRAsset Pydantic models)
- Create: `src/doc2md/engines/base.py` (EngineAdapter protocol + registry)
- Create: `src/doc2md/engines/markitdown_adapter.py`
- Create: `src/doc2md/engines/docling_adapter.py`
- Create: `tests/engines/test_markitdown_adapter.py`, `tests/engines/test_docling_adapter.py`

## Implementation Steps
1. Define IR Pydantic models with strict validation
2. Implement `EngineAdapter` protocol + module-level registry `register_engine(name, adapter_cls)`
3. **MarkItDown adapter:**
   - `pip install markitdown`
   - Call `MarkItDown().convert(path)` → parse `result.text_content` (markdown)
   - Walk markdown AST (use `mistune` or simple regex) → emit IR blocks
   - Supported formats: `.docx, .xlsx, .pptx, .html, .pdf, .png, .jpg, .csv`
   - Confidence heuristic: 0.85 for DOCX/XLSX, 0.5 for PDF (delegate to Docling)
4. **Docling adapter:**
   - `pip install docling`
   - `DocumentConverter().convert(path).document` → walk Docling doc model
   - Map Docling types → IR types (heading/table/figure/equation)
   - Supported: `.pdf, .docx, .pptx, .html, .png`
   - Confidence: derive from Docling's per-block confidence scores (avg)
5. Asset extraction: write images/tables to `tmp_dir/{doc_id}/assets/` with stable hash filenames; store relative path in IR
6. Equation handling: keep LaTeX inline as `$...$` in content
7. Write fixture-based tests: assert IR has expected block types + counts

## Success Criteria
- [x] IR Pydantic models with strict validation (ir.py)
- [x] EngineAdapter Protocol + registry (base.py)
- [x] MarkItDown adapter (lazy import, format-keyed confidence priors)
- [x] Docling adapter (markdown export + confidence heuristic)
- [x] Markdown→IRBlock parser (zero deps; headings, code, tables, lists, equations, quotes)
- [x] Adapters import time < 200ms (lazy engine load — verified by smoke test SLO)
- [x] All adapter tests green (38 pass + 1 skip when engines absent)
- [ ] DEFERRED to Phase 06: real-engine integration tests with curated DOCX/PDF fixtures

## Completion Notes (2026-04-29)
- Coverage 87% overall; 100% on `core/ir.py`, 95% on `engines/base.py`, 98% on `markdown_parser.py`
- Adapter tests use ImportError mocking + `find_spec`-gated real-call tests so suite stays fast and works pre-engine-install
- MarkItDown adapter PDF confidence pinned at 0.5 (intentional — router escalates to Docling)
- Docling adapter falls back to 0.80 heuristic when `confidence_scores` not exposed by the version installed

## Risk Assessment
- **Docling model download:** ~500MB, must cache. Set `HF_HOME` to project tmp; document offline pre-cache option.
- **MarkItDown PDF quality:** known weak. Confidence 0.5 forces router to prefer Docling for PDFs.
- **Docling output drift:** pin to specific minor version.
