"""Smart router — picks the engine for each file + manages fallback.

The routing table is data (a list of rules), not branches. Adding MinerU
in Phase 07 means uncommenting one line, not refactoring control flow.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from doc2md.core.format_detection import FileFeatures, detect_features
from doc2md.core.ir import IRDocument
from doc2md.engines.base import EngineAdapter, get_engine
from doc2md.utils.errors import EngineError, UnsupportedFormatError
from doc2md.utils.logging import get_logger

logger = get_logger(__name__)


class RoutingDecision(BaseModel):
    """Why-trail for a routing decision. Returned by `Router.detect`."""

    primary_engine: str
    fallback_chain: list[str] = Field(default_factory=list)
    detected_format: str
    is_scanned_pdf: bool = False
    has_formulas: bool = False
    rationale: str

    @property
    def engine_chain(self) -> list[str]:
        return [self.primary_engine, *self.fallback_chain]


@dataclass(frozen=True)
class _Rule:
    """One row of the routing table."""

    name: str
    matches: Callable[[FileFeatures], bool]
    primary: str
    fallback: list[str] = field(default_factory=list)
    rationale: str = ""


# Order matters — first-match wins. Scanned + formula rules sit above the
# generic PDF rule so they win when applicable.
_DEFAULT_RULES: tuple[_Rule, ...] = (
    _Rule(
        name="office",
        matches=lambda f: f.suffix in {".docx", ".xlsx", ".pptx", ".html", ".csv"},
        primary="markitdown",
        fallback=["docling"],
        rationale="MarkItDown owns Office formats; Docling fallback for unusual layouts",
    ),
    _Rule(
        name="pdf-scanned",
        matches=lambda f: f.is_pdf and f.is_scanned_pdf,
        primary="mineru",
        fallback=["docling", "markitdown"],
        rationale="Scanned PDF — MinerU OCR primary, Docling fallback for layout",
    ),
    _Rule(
        name="pdf-formula",
        matches=lambda f: f.is_pdf and f.has_formulas,
        primary="mineru",
        fallback=["docling", "markitdown"],
        rationale="Formulas detected — MinerU LaTeX extraction",
    ),
    _Rule(
        name="pdf",
        matches=lambda f: f.is_pdf,
        primary="docling",
        fallback=["mineru", "markitdown"],
        rationale="Digital PDF — Docling layout-aware primary",
    ),
    _Rule(
        name="image",
        matches=lambda f: f.suffix in {".png", ".jpg", ".jpeg"},
        primary="markitdown",
        fallback=["mineru", "docling"],
        rationale="Image — MarkItDown for diagrams, MinerU for scans",
    ),
)


class Router:
    """Detect features, pick engine, run with fallback chain."""

    def __init__(
        self,
        *,
        confidence_threshold: float = 0.7,
        rules: tuple[_Rule, ...] = _DEFAULT_RULES,
        disable_engines: frozenset[str] | None = None,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self._rules = rules
        self._disabled = disable_engines or frozenset()

    def _select_chain(self, primary: str, fallback: list[str]) -> tuple[str, list[str]]:
        """Drop disabled engines while preserving order; promote first survivor."""
        chain = [primary, *fallback]
        survivors = [name for name in chain if name not in self._disabled]
        if not survivors:
            return primary, []  # nothing left; let convert() fail naturally
        return survivors[0], survivors[1:]

    def detect(
        self,
        path: Path,
        *,
        force_engine: str | None = None,
    ) -> RoutingDecision:
        """Inspect file + apply rules → routing decision."""
        features = detect_features(path)

        if force_engine:
            return RoutingDecision(
                primary_engine=force_engine,
                fallback_chain=[],
                detected_format=features.detected_format,
                is_scanned_pdf=features.is_scanned_pdf,
                has_formulas=features.has_formulas,
                rationale=f"forced engine={force_engine!r}",
            )

        for rule in self._rules:
            if rule.matches(features):
                primary, fallback = self._select_chain(rule.primary, rule.fallback)
                if self._disabled and rule.primary != primary:
                    logger.warning(
                        "rule primary disabled — promoting fallback may reduce quality",
                        extra={
                            "rule": rule.name,
                            "original_primary": rule.primary,
                            "promoted_primary": primary,
                            "disabled": sorted(self._disabled),
                        },
                    )
                disabled_note = f" [disabled={sorted(self._disabled)}]" if self._disabled else ""
                return RoutingDecision(
                    primary_engine=primary,
                    fallback_chain=fallback,
                    detected_format=features.detected_format,
                    is_scanned_pdf=features.is_scanned_pdf,
                    has_formulas=features.has_formulas,
                    rationale=f"rule={rule.name}: {rule.rationale}{disabled_note}",
                )

        raise UnsupportedFormatError(path=path, detected_format=features.detected_format)

    def convert(
        self,
        path: Path,
        *,
        options: dict[str, Any] | None = None,
        force_engine: str | None = None,
    ) -> IRDocument:
        """Detect → run engine chain until confidence threshold met or chain exhausted."""
        decision = self.detect(path, force_engine=force_engine)
        logger.info(
            "routing decision",
            extra={
                "path": str(path),
                "primary": decision.primary_engine,
                "fallback": decision.fallback_chain,
                "rationale": decision.rationale,
            },
        )

        last_doc: IRDocument | None = None
        last_error: EngineError | None = None

        for engine_name in decision.engine_chain:
            try:
                adapter: EngineAdapter = get_engine(engine_name)
            except KeyError:
                logger.warning("engine not registered, skipping", extra={"engine": engine_name})
                continue

            try:
                doc = adapter.convert(path, options=options)
            except EngineError as exc:
                last_error = exc
                logger.warning(
                    "engine failed, trying next",
                    extra={"engine": engine_name, "reason": exc.reason},
                )
                continue

            last_doc = doc
            if doc.confidence >= self.confidence_threshold:
                return doc
            logger.info(
                "confidence below threshold, attempting fallback",
                extra={
                    "engine": engine_name,
                    "confidence": doc.confidence,
                    "threshold": self.confidence_threshold,
                },
            )

        if last_doc is not None:
            return last_doc
        if last_error is not None:
            raise last_error
        raise UnsupportedFormatError(path=path, detected_format=decision.detected_format)
