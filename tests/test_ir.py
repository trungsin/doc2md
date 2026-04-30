"""IR Pydantic model tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from doc2md.core.ir import IRAsset, IRBlock, IRDocument


def test_block_construction() -> None:
    b = IRBlock(type="heading", content="Title", level=1)
    assert b.type == "heading"
    assert b.level == 1


def test_block_rejects_unknown_type() -> None:
    with pytest.raises(ValidationError):
        IRBlock(type="garbage", content="x")  # type: ignore[arg-type]


def test_block_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        IRBlock(type="paragraph", content="x", made_up="nope")  # type: ignore[call-arg]


def test_document_confidence_bounds() -> None:
    with pytest.raises(ValidationError):
        IRDocument(
            blocks=[],
            source_path=Path("/tmp/x"),
            source_format="pdf",
            engine="docling",
            confidence=1.5,
        )


def test_document_block_count() -> None:
    doc = IRDocument(
        blocks=[
            IRBlock(type="heading", content="H1", level=1),
            IRBlock(type="paragraph", content="p1"),
            IRBlock(type="paragraph", content="p2"),
            IRBlock(type="table", content="| a | b |\n|---|---|"),
        ],
        source_path=Path("/tmp/x.docx"),
        source_format="docx",
        engine="markitdown",
        confidence=0.9,
    )
    assert doc.block_count("paragraph") == 2
    assert doc.block_count("heading") == 1
    assert doc.block_count("table") == 1


def test_asset_frozen() -> None:
    a = IRAsset(asset_id="img_001", path=Path("/tmp/x.png"), mime_type="image/png")
    with pytest.raises(ValidationError):
        a.caption = "later"  # type: ignore[misc]
