"""JSON writer for the RAG output schema.

Bundles the rendered markdown, source/engine metadata, structure-aware
chunks, and asset descriptors into a single deterministic JSON file.
Pydantic's `model_dump_json(indent=2)` keeps key order stable so two runs
on the same input diff cleanly.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from doc2md.core.ir import IRAsset, IRDocument
from doc2md.output.chunking import Chunk, chunk_blocks
from doc2md.output.markdown_writer import _atomic_write_text, render_markdown


class _SourceInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    format: str
    engine: str


class _AssetInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    path: str
    mime_type: str
    caption: str | None = None
    page: int | None = None


class RagDocument(BaseModel):
    """Top-level RAG payload — what `.json` writer emits."""

    model_config = ConfigDict(extra="forbid")

    source: _SourceInfo
    metadata: dict[str, object] = Field(default_factory=dict)
    markdown: str
    chunks: list[Chunk] = Field(default_factory=list)
    assets: list[_AssetInfo] = Field(default_factory=list)


def build_rag_document(doc: IRDocument, *, max_tokens: int = 512) -> RagDocument:
    """Assemble the RAG payload without touching the filesystem.

    Metadata keys are sorted so two engines emitting the same logical fields
    in different insertion orders still produce byte-identical JSON output.
    """
    raw_meta: dict[str, object] = {"confidence": doc.confidence, **doc.metadata}
    metadata = dict(sorted(raw_meta.items()))
    return RagDocument(
        source=_SourceInfo(
            path=str(doc.source_path),
            format=doc.source_format,
            engine=doc.engine,
        ),
        metadata=metadata,
        markdown=render_markdown(doc),
        chunks=chunk_blocks(doc.blocks, max_tokens=max_tokens),
        assets=[_asset_info(a) for b in doc.blocks for a in b.assets],
    )


def write_json(doc: IRDocument, dest: Path, *, max_tokens: int = 512) -> Path:
    """Serialize `RagDocument` → JSON file (atomic). Returns final path."""
    payload = build_rag_document(doc, max_tokens=max_tokens)
    text = payload.model_dump_json(indent=2) + "\n"
    return _atomic_write_text(text, dest)


def _asset_info(asset: IRAsset) -> _AssetInfo:
    return _AssetInfo(
        id=asset.asset_id,
        path=asset.path.as_posix(),
        mime_type=asset.mime_type,
        caption=asset.caption,
        page=asset.page,
    )
