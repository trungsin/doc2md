"""Engine adapter contract + registry.

Adapters import their heavy ML deps lazily inside `convert()` so importing
this package stays cheap (Phase 01 import-time SLO: < 2s).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from doc2md.core.ir import IRDocument


@runtime_checkable
class EngineAdapter(Protocol):
    """Adapter interface implemented by MarkItDown / Docling / MinerU wrappers."""

    name: str
    supported_formats: frozenset[str]
    requires_gpu: bool

    def convert(self, path: Path, *, options: dict[str, Any] | None = None) -> IRDocument:
        """Convert input file → IRDocument. Raises `EngineError` on failure."""
        ...


_REGISTRY: dict[str, EngineAdapter] = {}


def register_engine(adapter: EngineAdapter) -> None:
    """Register an adapter instance. Last write wins (intentional, eases testing)."""
    _REGISTRY[adapter.name] = adapter


def get_engine(name: str) -> EngineAdapter:
    """Return registered adapter by name. Raises `KeyError` if unknown."""
    return _REGISTRY[name]


def list_engines() -> list[EngineAdapter]:
    """Return all registered adapters in insertion order."""
    return list(_REGISTRY.values())


def clear_registry() -> None:
    """Test helper — wipe registered adapters."""
    _REGISTRY.clear()


def supports_format(adapter: EngineAdapter, suffix: str) -> bool:
    """Case-insensitive extension check (`.PDF` → `.pdf`)."""
    return suffix.lower() in adapter.supported_formats
