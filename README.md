# doc2md

Smart-router multi-engine converter: **Word / Excel / PDF → Markdown** for LLM/RAG, knowledge bases, archival, and authoring.

## Status

🚧 **Early development** — Phase 01 (Setup + Scaffolding) complete. Engine adapters land in Phase 02. See [`plans/20260429-doc2md-smart-router/plan.md`](./plans/20260429-doc2md-smart-router/plan.md).

## Architecture

```
CLI / Library / REST → Core API → Router → {MarkItDown | Docling | MinerU}
                                    │            │
                          format detection   confidence fallback
                                                 │
                              Post-processor → {.md | .md+assets | .json}
```

## Why three engines?

| Engine | Best at | License |
|---|---|---|
| **MarkItDown** (Microsoft) | DOCX, XLSX, PPTX, HTML — fast, CPU-only | MIT |
| **Docling** (IBM) | Complex PDF layout, tables, equations | Apache 2.0 |
| **MinerU** | Scanned PDFs (109-language OCR), formulas as LaTeX | Apache 2.0 |

The router picks the right engine for each file and falls back automatically when confidence is low.

## Quick start

```bash
# Install (development)
uv sync --all-extras --group dev

# Verify
uv run doc2md version
```

CLI commands land in Phase 05; library API lands in Phase 05; REST API in Phase 09.

## Output formats

- `--format md` — single markdown file with base64-embedded images
- `--format bundle` — markdown + sidecar `_assets/` folder (suits wikis)
- `--format json` — RAG-ready chunks with metadata + bounding boxes
- `--format all` — emit all three

## Development

```bash
uv run ruff check
uv run mypy src
uv run pytest
```

## License

MIT
