"""Structure-aware RAG chunker.

Tokenization uses `tiktoken` when installed; falls back to whitespace-split so
the core path keeps working without an extra dep. The chunker is greedy: pack
consecutive blocks until adding the next one would exceed `max_tokens`.

Hard rules (never violated even if a chunk goes slightly oversize):
- Tables are atomic — never split mid-row.
- Code blocks are atomic — splitting breaks syntax.
- A heading is carried as `heading_path` context, not consumed by the chunk.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from pydantic import BaseModel, ConfigDict, Field

from doc2md.core.ir import IRBlock

_ATOMIC_BLOCK_TYPES = frozenset({"table", "code", "equation", "image"})


class Chunk(BaseModel):
    """One slice of a document, sized for an embedding model."""

    model_config = ConfigDict(extra="forbid")

    id: str
    text: str
    tokens: int
    heading_path: list[str] = Field(default_factory=list)
    block_types: list[str] = Field(default_factory=list)
    page: int | None = None


def count_tokens(text: str) -> int:
    """Best-effort token count. tiktoken if available, else whitespace fallback."""
    try:
        import tiktoken
    except ImportError:
        return max(1, len(text.split()))
    try:
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return max(1, len(text.split()))


def chunk_blocks(
    blocks: Sequence[IRBlock],
    *,
    max_tokens: int = 512,
) -> list[Chunk]:
    """Greedy pack blocks into ≤max_tokens chunks. Headings carry as context."""
    chunks: list[Chunk] = []
    heading_stack: list[tuple[int, str]] = []
    buffer: list[IRBlock] = []
    buffer_tokens = 0

    def flush() -> None:
        nonlocal buffer, buffer_tokens
        if not buffer:
            return
        text = "\n\n".join(_render_for_chunk(b) for b in buffer).strip()
        if not text:
            buffer = []
            buffer_tokens = 0
            return
        chunk_id = f"chunk_{len(chunks) + 1:04d}"
        page = next((cast(int, b.metadata["page"]) for b in buffer if "page" in b.metadata), None)
        chunks.append(
            Chunk(
                id=chunk_id,
                text=text,
                tokens=count_tokens(text),
                heading_path=[h for _, h in heading_stack],
                block_types=[b.type for b in buffer],
                page=page,
            )
        )
        buffer = []
        buffer_tokens = 0

    for block in blocks:
        if block.type == "heading":
            flush()
            level = block.level or 1
            heading_stack = [(lvl, txt) for lvl, txt in heading_stack if lvl < level]
            heading_stack.append((level, block.content))
            continue

        block_text = _render_for_chunk(block)
        block_tokens = count_tokens(block_text)

        if block.type in _ATOMIC_BLOCK_TYPES:
            if buffer:
                flush()
            buffer = [block]
            buffer_tokens = block_tokens
            flush()
            continue

        if buffer_tokens + block_tokens > max_tokens and buffer:
            flush()
        buffer.append(block)
        buffer_tokens += block_tokens

    flush()
    return chunks


def _render_for_chunk(block: IRBlock) -> str:
    """Same rendering used by markdown writer — keeps chunk text faithful."""
    if block.type == "heading":
        return f"{'#' * (block.level or 1)} {block.content}"
    if block.type == "code":
        lang = cast(str, block.metadata.get("lang", ""))
        return f"```{lang}\n{block.content}\n```"
    if block.type == "equation":
        return f"$$\n{block.content}\n$$"
    if block.type == "quote":
        return "\n".join(f"> {line}" for line in block.content.splitlines())
    return block.content
