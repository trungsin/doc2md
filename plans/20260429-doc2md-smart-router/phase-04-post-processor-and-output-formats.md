---
phase: 4
title: "Post-processor and Output Formats"
status: completed
priority: P1
effort: "3d"
dependencies: [2]
tier: 1
---

# Phase 04: Post-processor and Output Formats

## Overview
Convert `IRDocument` to one of three output formats: pure markdown (`.md`), bundle (`.md + assets/`), or JSON for RAG. Includes normalization pass (whitespace, heading levels, table alignment).

## Requirements
- **Functional:** 3 output writers, configurable via `--output-format`. RAG JSON includes chunks ready for embedding.
- **Non-functional:** Deterministic output (same input → byte-identical output). Atomic writes.

## Architecture

```python
class OutputFormat(StrEnum):
    MD = "md"
    BUNDLE = "bundle"
    JSON = "json"
    ALL = "all"

class OutputWriter(Protocol):
    def write(self, doc: IRDocument, dest: Path) -> Path: ...

class Postprocessor:
    def normalize(self, doc: IRDocument) -> IRDocument:
        # heading-level normalization, whitespace trim, dedupe consecutive blank lines
        ...
    def chunk_for_rag(self, doc: IRDocument, *, max_tokens=512) -> list[Chunk]:
        # structure-aware: don't split mid-table, keep heading context
        ...
```

## Output Schemas

### `.md` (pure)
Single file, images base64-embedded as `![alt](data:image/png;base64,...)`. LaTeX inline `$...$` block `$$...$$`.

### Bundle (`.md + {name}_assets/`)
```
output/
├── document.md                # links to ./document_assets/...
└── document_assets/
    ├── images/img_001.png
    └── tables/table_001.csv   # optional structured table dump
```

### JSON (RAG)
```json
{
  "source": {"path":"...","format":"pdf","engine":"docling"},
  "metadata": {"pages": 12, "confidence": 0.91},
  "markdown": "...",
  "chunks": [
    {
      "id": "chunk_001",
      "text": "...",
      "tokens": 487,
      "heading_path": ["Chapter 1","Section 1.2"],
      "page": 3,
      "bbox": [x,y,w,h]
    }
  ],
  "assets": [{"id":"img_001","path":"...","caption":"..."}]
}
```

## Related Code Files
- Create: `src/doc2md/core/postprocessor.py` (normalize + chunk)
- Create: `src/doc2md/output/markdown_writer.py`
- Create: `src/doc2md/output/bundle_writer.py`
- Create: `src/doc2md/output/json_writer.py`
- Create: `src/doc2md/output/chunking.py` (structure-aware splitter)
- Create: `tests/output/test_*.py`

## Implementation Steps
1. **Normalizer:**
   - Demote/promote heading levels so document starts at H1
   - Collapse 3+ consecutive blank lines to 1
   - Trim trailing whitespace
   - Standardize bullet markers to `-`
2. **Chunker (RAG):**
   - Token counter via `tiktoken` (cl100k_base for OpenAI-family)
   - Greedy pack blocks until `max_tokens` reached
   - Never split a table block mid-row
   - Carry heading_path metadata for context
3. **Markdown writer:** join blocks → write via `Path.write_text`. Atomic via `tmp + rename`.
4. **Bundle writer:** copy assets from IR `assets[].source` → `{name}_assets/`, rewrite paths in markdown
5. **JSON writer:** Pydantic `model_dump_json(indent=2)` for stable diff
6. **Format `all`:** invoke all 3 writers
7. Property-based tests: roundtrip stability (md → IR is approximately stable)

## Success Criteria
- [ ] All 3 formats produce output for same IR input
- [ ] RAG JSON chunks ≤ 512 tokens, never split tables
- [ ] Heading hierarchy normalized (no jumps from H1→H4)
- [ ] Deterministic: 2 runs on same input produce identical bytes

## Risk Assessment
- **Tiktoken not installed by default:** lazy import with fallback to whitespace tokenizer
- **Asset path collisions across files:** prefix with sha256(content) hash
- **Markdown link encoding for non-ASCII:** URL-encode asset paths

## Open Questions (resolve in this phase)
- Default chunking strategy: structure-aware (per heading) is the default; `--chunk-strategy fixed|semantic` flag for alternatives
- Formula default: LaTeX inline `$...$`, configurable to `\(...\)`
