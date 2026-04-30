"""Intermediate Representation (IR) — engine-neutral document model.

All adapters convert their native output into `IRDocument`. Post-processor
and output writers consume IR exclusively, so adding a new engine never
ripples into format/output code.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BlockType = Literal[
    "heading",
    "paragraph",
    "table",
    "image",
    "code",
    "equation",
    "list",
    "quote",
]


class IRAsset(BaseModel):
    """Binary asset extracted during conversion (image, embedded table dump, etc)."""

    model_config = ConfigDict(frozen=True)

    asset_id: str
    path: Path
    mime_type: str
    caption: str | None = None
    bbox: tuple[float, float, float, float] | None = None
    page: int | None = None


class IRBlock(BaseModel):
    """A single semantic block. Content is markdown-flavored UTF-8 text."""

    model_config = ConfigDict(extra="forbid")

    type: BlockType
    content: str
    level: int | None = None
    metadata: dict[str, object] = Field(default_factory=dict)
    assets: list[IRAsset] = Field(default_factory=list)


class IRDocument(BaseModel):
    """Engine-neutral document. Adapters produce; post-processor/output consume."""

    model_config = ConfigDict(extra="forbid")

    blocks: list[IRBlock]
    source_path: Path
    source_format: str
    engine: str
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, object] = Field(default_factory=dict)

    def block_count(self, block_type: BlockType) -> int:
        """Convenience: count blocks of given type (handy in tests + heuristics)."""
        return sum(1 for b in self.blocks if b.type == block_type)
