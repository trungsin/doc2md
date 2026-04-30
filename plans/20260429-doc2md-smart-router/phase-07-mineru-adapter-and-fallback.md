---
phase: 7
title: "MinerU Adapter and Fallback"
status: completed
priority: P1
effort: "4d"
dependencies: [6]
tier: 2
---

# Phase 07: MinerU Adapter and Fallback

## Overview
Add MinerU adapter for scanned PDFs + formula-heavy docs. Wire into router fallback chain. Tune confidence thresholds based on benchmarks.

## Requirements
- **Functional:** OCR scanned PDFs (109 languages incl. Vietnamese), extract LaTeX equations. Confidence-based fallback works correctly.
- **Non-functional:** GPU acceleration (CUDA / MPS), CPU fallback functional but slow.

## Architecture

MinerU's API surface (as of 2026):
```python
from magic_pdf.pipe.UNIPipe import UNIPipe
from magic_pdf.rw.DiskReaderWriter import DiskReaderWriter

pipe = UNIPipe(pdf_bytes, jso_useful_key, image_writer)
pipe.pipe_classify()      # detect scan vs digital
pipe.pipe_analyze()       # layout + OCR + formula
result = pipe.pipe_mk_uni_format(...)  # markdown + structured JSON
```

## Related Code Files
- Create: `src/doc2md/engines/mineru_adapter.py`
- Modify: `src/doc2md/core/router.py` (enable MinerU rules)
- Modify: `pyproject.toml` (add `mineru` to `engines` extra group)
- Create: `tests/engines/test_mineru_adapter.py` (marked `gpu`)
- Create: `tests/integration/test_scan_vi.py` (Vietnamese OCR test)

## Implementation Steps
1. **Install + verify:**
   - `uv add magic-pdf` (MinerU package)
   - Pre-download models to `~/.cache/mineru/` — document offline mode
   - Test on `tests/fixtures/scanned/scan-en.pdf` from CLI before code
2. **Adapter implementation:**
   - Inherit `EngineAdapter`
   - Map MinerU markdown output + structured JSON → IR blocks
   - Equation blocks: type=`equation`, content=raw LaTeX
   - Image blocks with OCR'd caption
   - Confidence: derive from MinerU's per-block scores; fallback to 0.85 default if not provided
3. **Router activation:**
   - Uncomment MinerU rules from Phase 03 routing table
   - Add CLI flag `--no-gpu` to skip MinerU (force Docling fallback)
4. **Fallback tuning:**
   - Run mini-benchmark: 20 fixtures × 3 engines → measure quality (manual scoring) + time
   - Adjust `confidence_threshold` per format
   - Document benchmark results in `docs/benchmarks-tier-2.md`
5. **Vietnamese OCR validation:**
   - Test on 5+ Vietnamese scan fixtures
   - Spot-check accuracy vs ground truth (manual transcription)
   - Target ≥ 90% character accuracy

## Success Criteria
- [ ] MinerU adapter converts scanned PDF → IR with OCR text
- [ ] Vietnamese scan accuracy ≥ 90%
- [ ] Math formulas extracted as `$$...$$` LaTeX blocks
- [ ] Router fallback: when Docling confidence < threshold on scan, escalates to MinerU
- [ ] `--no-gpu` flag works (MinerU disabled gracefully)

## Risk Assessment
- **MinerU model size:** ~2-4GB. CI must skip download or use cached layer.
- **API instability:** MinerU is newer (2025); pin version, add adapter integration test running weekly to catch breakage
- **GPU memory pressure:** larger PDFs may OOM on 8GB GPU; add page-by-page streaming option
- **Vietnamese diacritics:** if accuracy < 90%, document workaround (PaddleOCR or pre-process with image enhancement)

## Open Questions
- Does MinerU stream by page or load full PDF? Affects memory.
- LaTeX equation grouping: keep inline `$...$` for short, block `$$...$$` for tall? → use MinerU's classification
