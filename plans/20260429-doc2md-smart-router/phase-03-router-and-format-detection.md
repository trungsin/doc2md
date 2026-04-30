---
phase: 3
title: "Router and Format Detection"
status: completed
priority: P1
effort: "2d"
dependencies: [2]
tier: 1
---

# Phase 03: Router and Format Detection

## Overview
Implement format detection + routing logic that picks the optimal engine for each input, with confidence-based fallback chain.

## Requirements
- **Functional:** Detect format from magic bytes + extension + content heuristics. Route to primary engine. Trigger fallback if confidence < threshold.
- **Non-functional:** Detection < 100ms per file. Stateless, testable.

## Architecture

```python
class RoutingDecision(BaseModel):
    primary_engine: str
    fallback_chain: list[str]
    detected_format: str
    is_scanned_pdf: bool
    has_formulas: bool
    rationale: str

class Router:
    def detect(self, path: Path) -> RoutingDecision: ...
    def convert(self, path: Path, options: dict) -> IRDocument:
        decision = self.detect(path)
        for engine_name in [decision.primary_engine, *decision.fallback_chain]:
            adapter = registry.get(engine_name)
            doc = adapter.convert(path, options)
            if doc.confidence >= self.confidence_threshold:
                return doc
        return doc  # return best-effort last attempt
```

## Routing Table

| Detected | Primary | Fallback chain |
|---|---|---|
| `.docx`, `.xlsx`, `.pptx`, `.html` | markitdown | docling |
| `.pdf` text-layer (>= 50% text) | docling | markitdown |
| `.pdf` scanned (< 10% text) | mineru (Phase 07) | docling |
| `.pdf` with formulas detected | mineru (Phase 07) | docling |
| `.png`, `.jpg` | mineru (Phase 07) | markitdown |

## Related Code Files
- Create: `src/doc2md/core/router.py`
- Create: `src/doc2md/core/format_detection.py`
- Create: `tests/core/test_router.py`, `tests/core/test_format_detection.py`

## Implementation Steps
1. **Format detection** (`format_detection.py`):
   - `python-magic` for MIME type
   - Extension fallback
   - For PDF: open with PyMuPDF, compute `text_chars / total_pages` ratio → scanned if ratio < threshold (default 100 chars/page)
   - Formula heuristic: regex search for `\\[a-zA-Z]+\{`, `\\frac`, `\\sum`, `\\int`, ASCIIMath patterns in extracted text
2. **Router** (`router.py`):
   - Routing table as data (dict), not code branches — easy to extend
   - Configurable `confidence_threshold` (default 0.7)
   - Skip MinerU rules in Phase 03 (commented `# Phase 07`); router still routes correctly without it
3. Logging at INFO: log decision rationale per file
4. Tests with synthetic IR returns to verify fallback triggers correctly

## Success Criteria
- [ ] Correct format detection for all 5 sample types
- [ ] Scanned PDF detection true-positive rate ≥ 95% on test fixtures
- [ ] Formula detection no false-positive on plain prose
- [ ] Fallback triggers when confidence < 0.7

## Risk Assessment
- **Mis-detection of scanned-vs-digital PDF:** allow `--force-engine` CLI flag to override
- **`python-magic` on Windows:** requires libmagic binary; document Windows install or fallback to pure-Python `filetype`
