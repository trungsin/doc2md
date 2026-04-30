"""Bundle writer: `document.md + document_assets/`.

Copies every asset referenced by image blocks into `{stem}_assets/images/`
(prefixed with a sha256 slice to avoid collisions across documents) and
rewrites the markdown so links point at the new relative paths.

Non-image assets are tolerated but not currently routed — Phase 07 (MinerU)
adds tables-as-CSV exports which will land under `{stem}_assets/tables/`.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from doc2md.core.ir import IRAsset, IRBlock, IRDocument
from doc2md.output.markdown_writer import write_markdown


def write_bundle(doc: IRDocument, dest_dir: Path, *, stem: str | None = None) -> Path:
    """Materialize markdown + assets folder. Returns the markdown file path."""
    stem = stem or doc.source_path.stem or "document"
    dest_dir.mkdir(parents=True, exist_ok=True)
    assets_root = dest_dir / f"{stem}_assets"

    rewritten = [_rewrite_asset_paths(b, assets_root) for b in doc.blocks]
    bundled = doc.model_copy(update={"blocks": rewritten})

    md_path = dest_dir / f"{stem}.md"
    write_markdown(bundled, md_path)
    return md_path


def _rewrite_asset_paths(block: IRBlock, assets_root: Path) -> IRBlock:
    if not block.assets:
        return block
    new_assets = [_copy_asset(a, assets_root) for a in block.assets]
    return block.model_copy(update={"assets": new_assets})


def _copy_asset(asset: IRAsset, assets_root: Path) -> IRAsset:
    """Copy source → assets_root/{kind}/{hash}-{name}, return updated IRAsset."""
    kind_dir = assets_root / _kind_for(asset.mime_type)
    kind_dir.mkdir(parents=True, exist_ok=True)

    src = asset.path
    if not src.exists():
        return asset

    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:12]
    dest = kind_dir / f"{digest}-{src.name}"
    if not dest.exists():
        shutil.copy2(src, dest)

    relative = Path(assets_root.name) / dest.relative_to(assets_root)
    return asset.model_copy(update={"path": relative})


def _kind_for(mime: str) -> str:
    if mime.startswith("image/"):
        return "images"
    if mime in {"text/csv", "application/csv"}:
        return "tables"
    return "files"
