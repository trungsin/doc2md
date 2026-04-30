"""doc2md - Smart router multi-engine converter for Word/Excel/PDF to Markdown."""

from doc2md.utils.errors import (
    Doc2MdError,
    EngineError,
    OutputError,
    RouterError,
    UnsupportedFormatError,
)

__version__ = "0.1.0"


def __getattr__(name: str) -> object:
    """Lazy public API — `from doc2md import convert` won't pull engines until use."""
    if name in {"convert", "ConvertOptions", "ConvertResult"}:
        from doc2md import api_lib

        return getattr(api_lib, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ConvertOptions",
    "ConvertResult",
    "Doc2MdError",
    "EngineError",
    "OutputError",
    "RouterError",
    "UnsupportedFormatError",
    "__version__",
    "convert",
]
