"""Render `IRDocument` to a single markdown file.

Atomic write via `tmp + rename` so partial writes never replace a real file.

Image rendering has two modes:
- `embed_assets=True` (default for pure `.md` writer) — base64-encode the
  asset bytes inline so the file is self-contained. This is what the plan
  spec calls for in `--output-format md`.
- `embed_assets=False` — emit a relative `![alt](path)` link. Used by the
  bundle writer (after asset paths have been rewritten) and the JSON
  writer (where assets are listed separately and bytes shouldn't bloat
  the payload).
"""

from __future__ import annotations

import base64
import os
import tempfile
from pathlib import Path
from typing import cast

from doc2md.core.ir import IRAsset, IRBlock, IRDocument


def render_markdown(doc: IRDocument, *, embed_assets: bool = False) -> str:
    """Join all blocks into a single markdown string."""
    parts = [_render_block(b, embed_assets=embed_assets) for b in doc.blocks]
    body = "\n\n".join(p for p in parts if p)
    return body.rstrip() + "\n" if body else ""


def write_markdown(doc: IRDocument, dest: Path) -> Path:
    """Render + atomic write. Returns the final path. Embeds image bytes
    so the resulting `.md` is self-contained per the spec."""
    text = render_markdown(doc, embed_assets=True)
    return _atomic_write_text(text, dest)


def _render_block(block: IRBlock, *, embed_assets: bool) -> str:
    if block.type == "heading":
        level = max(1, min(6, block.level or 1))
        return f"{'#' * level} {block.content}".strip()
    if block.type == "code":
        lang = cast(str, block.metadata.get("lang", ""))
        return f"```{lang}\n{block.content}\n```"
    if block.type == "equation":
        return f"$$\n{block.content}\n$$"
    if block.type == "quote":
        return "\n".join(f"> {line}" for line in block.content.splitlines())
    if block.type == "image":
        if block.assets:
            return _render_image(block, block.assets[0], embed_assets=embed_assets)
        return block.content
    return block.content


def _render_image(block: IRBlock, asset: IRAsset, *, embed_assets: bool) -> str:
    alt = block.content or asset.caption or asset.asset_id
    if embed_assets and asset.path.is_absolute() and asset.path.exists():
        encoded = base64.b64encode(asset.path.read_bytes()).decode("ascii")
        return f"![{alt}](data:{asset.mime_type};base64,{encoded})"
    return f"![{alt}]({asset.path.as_posix()})"


def _atomic_write_text(text: str, dest: Path) -> Path:
    """Write to a sibling tmpfile then rename — never leave dest half-written."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=f".{dest.name}.", dir=dest.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp_path, dest)
    except Exception:
        Path(tmp_path).unlink(missing_ok=True)
        raise
    return dest
