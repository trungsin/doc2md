"""Exception hierarchy for doc2md.

All errors derive from `Doc2MdError` so callers can catch the family with one except.
"""

from __future__ import annotations

from pathlib import Path


class Doc2MdError(Exception):
    """Base for all doc2md exceptions."""


class EngineError(Doc2MdError):
    """Engine adapter failed to convert a file."""

    def __init__(self, engine: str, path: Path | str, reason: str) -> None:
        self.engine = engine
        self.path = Path(path)
        self.reason = reason
        super().__init__(f"engine={engine!r} path={self.path} reason={reason}")


class RouterError(Doc2MdError):
    """Routing/format-detection layer failure."""


class UnsupportedFormatError(RouterError):
    """No registered engine can handle the detected format."""

    def __init__(self, path: Path | str, detected_format: str) -> None:
        self.path = Path(path)
        self.detected_format = detected_format
        super().__init__(f"unsupported format={detected_format!r} for path={self.path}")


class OutputError(Doc2MdError):
    """Output writer failed (filesystem, encoding, asset copy)."""
