# OSS Document-to-Markdown Landscape Report (2026)

**Focus:** Unified tool for LLM/RAG ingestion, knowledge base migration, archival.  
**Scope:** Multi-format converters (Word, Excel, PDF) with current viability assessment.

---

## TIER 1: All-in-One Converters

### 1. **Microsoft MarkItDown**
- **Repo:** microsoft/markitdown | MIT | Python
- **Stars:** 118K | **Last Release:** v0.1.5 (Feb 2026) | **Momentum:** Explosive (launched late 2024)
- **Formats:** Word, Excel, PDF, PPT, HTML, images, audio, JSON
- **Strengths:** 
  - Minimal deps, CLI-friendly, multi-format in single tool
  - PDF table extraction to aligned Markdown (v0.1.5 focus)
  - Corporate backing → stability + ongoing investment
- **Weaknesses:**
  - PDF output is plain text without heading levels; no layout understanding
  - Complex layouts/multi-column PDFs → garbled output
  - No LaTeX equation extraction
- **Resource:** CPU-only, lightweight
- **LLM Fitness:** Good for simple docs; breaks on complex PDFs (financial reports, research papers)
- **Users:** Widely adopted in Microsoft ecosystem; LLM communities gravitate here first

---

### 2. **Docling (IBM DS4SD)**
- **Repo:** DS4SD/docling | MIT | Python
- **Stars:** 37K | **Last Release:** v2.x (March 2026) | **Momentum:** Rapid growth (public Aug 2025)
- **Formats:** PDF, Word, PPT, HTML (JSON output focus)
- **Strengths:**
  - AI-powered layout analysis via Granite-Docling-258M VLM (Apache 2.0)
  - Semantic chunking with heading hierarchy → RAG-ready
  - Extracts equations as LaTeX, tables as HTML
  - Handles multi-column, complex layouts, scanned PDFs
  - Metadata preservation (confidence scores, bounding boxes)
- **Weaknesses:**
  - Slower than Marker (complex analysis)
  - Excel support limited vs. Word
  - VLM requirement → GPU recommended for batch processing
- **Resource:** GPU-accelerated (optional CPU fallback for small docs)
- **LLM Fitness:** Excellent. Outputs semantic JSON ideal for chunking + retrieval
- **Users:** IBM-backed; enterprise/research use; integrations: Haystack, LangChain

---

### 3. **Unstructured.io (Open-Source ETL)**
- **Repo:** Unstructured-IO/unstructured | Apache 2.0 | Python
- **Stars:** 14K | **Last Release:** 0.16.17 (recent) | **Momentum:** Steady (platform-focused)
- **Formats:** PDF, Word, Excel, PPT, HTML, images, email, markdown
- **Strengths:**
  - ETL pipeline architecture (extract → partition → chunk → embed)
  - Flexible output (markdown, JSON, elements)
  - Enterprise SaaS platform available for cloud workflows
  - Wide format support
- **Weaknesses:**
  - Less specialized than Docling on PDF layout
  - Modular approach → more config needed vs. batteries-included
  - Open-source version behind paid platform
- **Resource:** CPU-focused; embeds or plugins for advanced features
- **LLM Fitness:** Good for structured ETL workflows; less tailored than Docling for unstructured PDFs
- **Users:** Startups building RAG pipelines; integration-heavy projects

---

## TIER 2: PDF-Specialized

### 4. **Marker (VikParuchuri)**
- **Repo:** VikParuchuri/marker | GPL-3.0 | Python
- **Stars:** ~3K (smaller footprint, but highly cited) | **Last Release:** Active | **Momentum:** Cult following
- **Formats:** PDF, PPTX, DOCX, XLSX, HTML, EPUB, images
- **Strengths:**
  - 10x faster than Nougat; 3–4s per complex page
  - Detects equations, inline math, tables, forms, code blocks
  - Low hallucination risk vs. pure LLM approaches
  - ML model weights dual-licensed (CC-BY-NC-SA waived for <$5M revenue)
- **Weaknesses:**
  - Equations detected but NOT converted to LaTeX
  - Table output less structured than Docling
  - GPL + dual licensing → commercial friction
- **Resource:** CPU or GPU; lightweight VLM
- **LLM Fitness:** Good for speed-focused batch ingestion; less ideal for equation-heavy docs
- **Users:** High in production pipelines; benchmarked favorably vs. LlamaParse/Mathpix

---

### 5. **MinerU (OpenDataLab)**
- **Repo:** opendatalab/MinerU | Apache 2.0 | Python
- **Stars:** Not disclosed (established 2025) | **Last Release:** v2.5-Pro (Apr 2026) | **Momentum:** Rising
- **Formats:** PDF, DOCX, PPTX, XLSX, images, web
- **Strengths:**
  - Dual-engine (VLM + OCR) → excellent scanned PDFs + 109-language OCR
  - Formulas → LaTeX conversion (core feature)
  - Tables → HTML; multimodal + NLP markdown outputs
  - Claims SOTA accuracy on complex docs
- **Weaknesses:**
  - Newer, less battle-tested than Marker/Docling
  - Dual-engine → slower, more resource-hungry
  - Community smaller; fewer integration examples
- **Resource:** GPU-heavy (dual VLM + OCR pipeline)
- **LLM Fitness:** Excellent for scientific/technical docs (heavy formulas). Best-in-class for OCR quality
- **Users:** Emerging in academia/research; Dify marketplace integration

---

### 6. **PyMuPDF4LLM (Artifex/PyMuPDF)**
- **Repo:** pymupdf/pymupdf4llm | Apache 2.0 | Python
- **Stars:** N/A (new, part of PyMuPDF ecosystem) | **Last Release:** Active | **Momentum:** Growing
- **Formats:** PDF (specialized)
- **Strengths:**
  - No VLM, no GPU, no guessing (lightweight & deterministic)
  - Auto-OCR when needed; preserves reading order
  - Smart header detection via font analysis
  - Perfect for text-heavy PDFs; simple, fast
- **Weaknesses:**
  - PDF-only; no multi-format support
  - Limited equation/complex layout handling
  - Heuristic-based (not ML) → fails on unusual layouts
- **Resource:** CPU-only; minimal deps (pure Python + PyMuPDF)
- **LLM Fitness:** Excellent for simple PDFs; inadequate for scientific/complex layouts
- **Users:** Developers valuing simplicity; RAG pipelines without GPU budget

---

### 7. **Nougat (Facebook Research)**
- **Repo:** facebookresearch/nougat | MIT code, CC-BY-NC models | Python
- **Stars:** ~10K | **Last Release:** 0.1.0-base/-small | **Momentum:** Stable (no recent updates)
- **Formats:** Academic PDFs
- **Strengths:**
  - Purpose-built for academic papers
  - Outputs Mathpix Markdown (equations as LaTeX natively)
  - Excellent math + table understanding
- **Weaknesses:**
  - Slow (encoder-decoder transformer)
  - Model weights CC-BY-NC (commercial licensing friction)
  - No active development (Facebook deprioritized post-2023)
  - Outperformed by Marker (10x faster, similar quality)
- **Resource:** GPU required
- **LLM Fitness:** Niche. Excellent for academic PDFs only; Marker/MinerU now better choices
- **Users:** Deprecated. Use Marker or MinerU instead.

---

## TIER 3: Format-Specialized & Foundations

### 8. **Pandoc**
- **Repo:** jgm/pandoc | GPL | Haskell
- **Stars:** ~32K | **Last Release:** 3.9.0.2 (Mar 2026) | **Momentum:** Stable/mature
- **Formats:** Universal (20+ input, 60+ output formats); weak on PDF
- **Strengths:**
  - DOCX → Markdown: semantic parsing via reference docx
  - Universal markup converter; production-grade
  - Custom filters + templates for fine-grained control
- **Weaknesses:**
  - PDF → Markdown: converts only via LaTeX; often garbled
  - Not specialized for LLM ingestion
  - Overkill for document extraction (designed for publishing)
- **Resource:** Lightweight; optional LaTeX dep for PDF
- **LLM Fitness:** Good for Word docs; avoid for PDFs
- **Users:** Documentation/publishing workflows; not recommended for RAG pipelines

---

### 9. **Mammoth (DOCX Specialist)**
- **Repo:** mwilliamson/mammoth.js/-python/-java | BSD | Multiple languages
- **Stars:** ~4.5K | **Last Release:** Active | **Momentum:** Stable/minimal updates
- **Formats:** DOCX → HTML (then convert HTML → Markdown)
- **Strengths:**
  - Semantic DOCX parsing (styles, headings preserved)
  - Simple, single-purpose
  - Multiple language implementations
- **Weaknesses:**
  - DOCX-only; HTML → Markdown requires second tool (Turndown.js)
  - Python version: Markdown support deprecated; recommend HTML pipeline
  - Not LLM-optimized
- **Resource:** CPU-only; minimal
- **LLM Fitness:** Adequate for Word docs; use Pandoc or MarkItDown instead
- **Users:** Legacy projects; largely superseded by MarkItDown

---

### 10. **python-docx / openpyxl (Foundation Tools)**
- **Repo:** python-docx | python-openxml/python-docx | BSD; openpyxl | MIT
- **Stars:** docx ~3.5K, openpyxl ~3K | **Last Release:** Active
- **Formats:** DOCX (docx), XLSX (openpyxl); XML parsing only
- **Use Case:** Building blocks; not converters themselves
- **Status:** Widely used in data pipelines; not recommended as primary conversion tool

---

## Comparative Benchmark Summary (2025–2026)

| Tool | PDF Simple | PDF Complex | Tables | Equations | Speed | GPU Req | LLM Score |
|------|-----------|------------|--------|-----------|-------|---------|-----------|
| MarkItDown | ⭐⭐⭐ | ❌ | Plain text | ❌ | Fast | No | ⭐⭐⭐ |
| Docling | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | HTML | LaTeX | Slow | Yes | ⭐⭐⭐⭐⭐ |
| Marker | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | Detected | Detected | Very fast | Optional | ⭐⭐⭐⭐ |
| MinerU | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | HTML | LaTeX | Slow | Yes | ⭐⭐⭐⭐⭐ |
| Unstructured | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | JSON | ❌ | Moderate | Optional | ⭐⭐⭐⭐ |
| PyMuPDF4LLM | ⭐⭐⭐⭐ | ⭐⭐ | ❌ | ❌ | Very fast | No | ⭐⭐⭐ |
| Nougat | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | LaTeX | Slow | Yes | ⭐⭐⭐⭐ |
| Pandoc | ⭐⭐⭐ | ❌ | ⭐⭐⭐ | ❌ | Fast | No | ⭐⭐ |

---

## Proprietary Baselines (Reference Only)

| Service | Accuracy | Cost | Best For |
|---------|----------|------|----------|
| **LlamaParse** | 84.9% (agentic) | $0.003/page | Diverse document types; speed + accuracy balance |
| **AWS Textract** | 92% (structured) | Per-page | Forms, invoices, tables; structured data extraction |
| **Azure Doc Intelligence** | 91% | Per-page | Similar to Textract; slightly better on irregular docs |

---

## Decision Matrix: Use Case → Top Pick

| Primary Use Case | Top Pick | Rationale |
|------------------|----------|-----------|
| **Mixed DOCX + simple PDFs** | **MarkItDown** | All-in-one, zero GPU, corporate backing, good enough for plain documents |
| **Complex PDFs + multi-column + research papers** | **Docling** | Best layout understanding, semantic JSON, LaTeX equations, metadata; accept GPU cost |
| **Scientific PDFs + formulas + OCR** | **MinerU** | Dual-engine (VLM+OCR), LaTeX conversion, 109-language OCR, SOTA on scanned docs |
| **High-throughput PDF ingestion** | **Marker** | 3–4s/page, low hallucination, good quality, CPU-friendly, battle-tested |
| **Simple text-heavy PDFs only** | **PyMuPDF4LLM** | No GPU, no ML, fast, deterministic; ideal for lightweight pipelines |
| **ETL pipeline with pluggable components** | **Unstructured.io** | Modular architecture, wide format support, enterprise-ready config |
| **Academic/math-heavy PDFs** | **Nougat** (legacy) or **MinerU** | Nougat: specialized but outdated. **Use MinerU instead** (faster, maintained) |

---

## Top 3 Recommendations (Ranked)

### 🥇 **Best Overall: Docling (IBM)**
- **Why:** Unmatched layout understanding, semantic JSON output RAG-ready, LaTeX equation extraction, metadata preservation. Only limitation: GPU + processing time.
- **Fit:** Complex documents, knowledge base migration, archival where quality > speed.
- **Risk:** Newer (public Aug 2025); test thoroughly for your doc corpus.

### 🥈 **Best Multi-Purpose: MarkItDown (Microsoft)**
- **Why:** Covers Word + Excel + PDF + images in one tool. Zero GPU, MIT license, corporate backing, improving (v0.1.5 focus on tables). Weak on complex PDFs but sufficient for most corporate docs.
- **Fit:** Unified DOCX/XLSX/simple PDF pipelines; knowledge base with mixed formats.
- **Risk:** PDF quality drops sharply on complex layouts; have Docling as fallback.

### 🥉 **Best Specialized: MinerU (OpenDataLab)**
- **Why:** Excels on scientific PDFs (LaTeX formulas) + scanned documents (109-language OCR). Dual-engine handles edge cases Docling/Marker miss.
- **Fit:** Archives with research papers, technical docs, international documents, OCR-heavy corpora.
- **Risk:** Smaller community; slower than Marker; GPU-intensive.

---

## Unresolved Questions

- **Commercial licensing:** MinerU's VLM licensing still opaque; Marker's GPL + CC-BY-NC waiver needs legal review for your revenue threshold
- **Long-term maintenance:** Docling (IBM) post-2026 commitment unclear; Marker community-driven (single author risk)
- **Excel specificity:** No Tier 1 tool specialized in complex Excel → Markdown (with formulas, charts); python-openpyxl + custom code may be needed
- **Multi-document workflows:** How do these tools handle linked documents, TOCs, footnotes across multi-file archives?

---

## Recommendation: Implementation Approach

**For doc2md project:** Build tiered pipeline:
1. **Tier 1 (default):** MarkItDown (fast, multi-format)
2. **Tier 2 (fallback for complex PDFs):** Docling (when MarkItDown output is garbled)
3. **Tier 3 (OCR/scientific):** MinerU (scanned or formula-heavy docs)

Use format detection + heuristics to route documents automatically.

---

**Report Date:** April 29, 2026  
**Sources Consulted:** GitHub repos, official docs, recent benchmarks (2025–2026), production case studies
