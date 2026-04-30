"""Normalization + RAG chunking pass over `IRDocument`.

Normalization keeps output deterministic and reader-friendly:
- Rebase heading levels so the smallest heading is H1.
- Standardize bullet markers (`*`, `+` → `-`) inside list blocks.
- Strip trailing whitespace and collapse runs of blank lines.

Chunking delegates to `output.chunking` so the RAG splitter is reusable
outside the post-processor (e.g., from the API layer).
"""

from __future__ import annotations

import re

from doc2md.core.ir import IRBlock, IRDocument
from doc2md.output.chunking import Chunk, chunk_blocks

_BLANK_RUN_RE = re.compile(r"\n{3,}")
_BULLET_RE = re.compile(r"^(\s*)[*+]\s+", re.MULTILINE)


class Postprocessor:
    """Apply normalization and produce RAG chunks from an IRDocument."""

    def normalize(self, doc: IRDocument) -> IRDocument:
        blocks = [self._normalize_block(b) for b in doc.blocks]
        blocks = _rebase_headings(blocks)
        return doc.model_copy(update={"blocks": blocks})

    def chunk_for_rag(self, doc: IRDocument, *, max_tokens: int = 512) -> list[Chunk]:
        return chunk_blocks(doc.blocks, max_tokens=max_tokens)

    @staticmethod
    def _normalize_block(block: IRBlock) -> IRBlock:
        content = _BLANK_RUN_RE.sub("\n\n", block.content)
        content = "\n".join(line.rstrip() for line in content.splitlines()).strip("\n")
        if block.type == "list":
            content = _BULLET_RE.sub(r"\1- ", content)
        updates: dict[str, object] = {"content": content}
        if block.type == "heading" and block.level is not None:
            updates["level"] = max(1, min(6, block.level))
        return block.model_copy(update=updates)


def _rebase_headings(blocks: list[IRBlock]) -> list[IRBlock]:
    """Shift heading levels so the smallest in the doc becomes 1.

    No-op when there are no headings or the smallest is already H1.
    Caps at H6 — markdown's hard limit.
    """
    levels = [b.level for b in blocks if b.type == "heading" and b.level is not None]
    if not levels:
        return blocks
    shift = min(levels) - 1
    if shift <= 0:
        return blocks
    rebased: list[IRBlock] = []
    for b in blocks:
        if b.type == "heading" and b.level is not None:
            new_level = max(1, min(6, b.level - shift))
            rebased.append(b.model_copy(update={"level": new_level}))
        else:
            rebased.append(b)
    return rebased
