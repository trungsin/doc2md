"""Top-level library facade — `from doc2md import convert`.

Thin orchestration: register default engines (idempotent) → route → run
through postprocessor → write to the requested format(s). Designed so a
caller never imports the engine modules directly.

Engines self-register via `register()` helpers so importing this module
does NOT pull MarkItDown / Docling. We register on first `convert()` call.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from doc2md.core.ir import IRDocument
from doc2md.core.postprocessor import Postprocessor
from doc2md.core.router import Router, RoutingDecision
from doc2md.engines.base import list_engines
from doc2md.output.bundle_writer import write_bundle
from doc2md.output.json_writer import write_json
from doc2md.output.markdown_writer import write_markdown
from doc2md.utils.logging import get_logger

logger = get_logger(__name__)

OutputFormat = Literal["md", "bundle", "json", "all"]
_VALID_FORMATS: frozenset[str] = frozenset({"md", "bundle", "json", "all"})


class ConvertOptions(BaseModel):
    """Typed config bundle for `convert()`. All fields have sensible defaults."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    output_format: OutputFormat = "md"
    output_dir: Path | None = None
    engine: str | None = None
    chunk_max_tokens: int = Field(default=512, ge=32)
    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    disable_gpu_engines: bool = False


class ConvertResult(BaseModel):
    """What `convert()` returns. Self-describing for downstream tooling."""

    model_config = ConfigDict(extra="forbid")

    source_path: Path
    output_paths: list[Path]
    engine_used: str
    confidence: float
    duration_ms: float
    routing_decision: RoutingDecision


def convert(
    source: str | Path,
    *,
    options: ConvertOptions | None = None,
    output_format: OutputFormat = "md",
    output_dir: str | Path | None = None,
    engine: str | None = None,
    chunk_max_tokens: int = 512,
    confidence_threshold: float = 0.7,
    disable_gpu_engines: bool = False,
) -> ConvertResult:
    """Convert a single file to the requested output format(s).

    Pass `options=ConvertOptions(...)` for typed config; individual kwargs
    are honored when no options object is given. `output_format="all"`
    writes md + bundle + json side-by-side. `disable_gpu_engines=True`
    drops GPU-only engines (currently MinerU) from the routing chain.
    """
    if options is not None:
        output_format = options.output_format
        output_dir = options.output_dir
        engine = options.engine
        chunk_max_tokens = options.chunk_max_tokens
        confidence_threshold = options.confidence_threshold
        disable_gpu_engines = options.disable_gpu_engines

    if output_format not in _VALID_FORMATS:
        raise ValueError(
            f"unknown output_format={output_format!r}; expected one of {sorted(_VALID_FORMATS)}"
        )

    src = Path(source).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(src)

    out_dir = Path(output_dir).expanduser().resolve() if output_dir else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    ensure_default_engines_registered()

    if engine is not None:
        known = {a.name for a in list_engines()}
        if engine not in known:
            raise ValueError(f"unknown engine={engine!r}; registered engines: {sorted(known)}")

    disabled = _gpu_engine_names() if disable_gpu_engines else frozenset()

    started = time.perf_counter()
    router = Router(confidence_threshold=confidence_threshold, disable_engines=disabled)
    decision = router.detect(src, force_engine=engine)
    doc = router.convert(src, force_engine=engine)
    normalized = Postprocessor().normalize(doc)
    output_paths = _write_outputs(
        normalized,
        out_dir=out_dir,
        output_format=output_format,
        chunk_max_tokens=chunk_max_tokens,
    )
    duration_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "convert complete",
        extra={
            "source": str(src),
            "engine": doc.engine,
            "confidence": doc.confidence,
            "outputs": [str(p) for p in output_paths],
            "duration_ms": duration_ms,
        },
    )

    return ConvertResult(
        source_path=src,
        output_paths=output_paths,
        engine_used=doc.engine,
        confidence=doc.confidence,
        duration_ms=duration_ms,
        routing_decision=decision,
    )


_REGISTRATION_LOCK = threading.Lock()


def ensure_default_engines_registered() -> None:
    """Idempotent + thread-safe: register MarkItDown + Docling + MinerU adapters.

    Adapters' heavy ML deps stay lazy — registration only constructs the
    adapter instance; library imports happen inside `adapter.convert()`.
    The lock prevents racy double-registration when batch CLI workers
    hit `convert()` concurrently.
    """
    with _REGISTRATION_LOCK:
        registered = {a.name for a in list_engines()}
        if "markitdown" not in registered:
            from doc2md.engines.markitdown_adapter import register as _register_mid

            _register_mid()
        if "docling" not in registered:
            from doc2md.engines.docling_adapter import register as _register_doc

            _register_doc()
        if "mineru" not in registered:
            from doc2md.engines.mineru_adapter import register as _register_mineru

            _register_mineru()


def _gpu_engine_names() -> frozenset[str]:
    """Names of registered engines flagged `requires_gpu=True`."""
    return frozenset(a.name for a in list_engines() if getattr(a, "requires_gpu", False))


def _write_outputs(
    doc: IRDocument,
    *,
    out_dir: Path,
    output_format: OutputFormat,
    chunk_max_tokens: int,
) -> list[Path]:
    stem = doc.source_path.stem or "document"
    paths: list[Path] = []
    if output_format in {"md", "all"}:
        paths.append(write_markdown(doc, out_dir / f"{stem}.md"))
    if output_format in {"bundle", "all"}:
        # Bundle writes its own .md inside out_dir; rename to avoid clobber when "all"
        bundle_dir = out_dir / f"{stem}_bundle" if output_format == "all" else out_dir
        paths.append(write_bundle(doc, bundle_dir, stem=stem))
    if output_format in {"json", "all"}:
        paths.append(write_json(doc, out_dir / f"{stem}.json", max_tokens=chunk_max_tokens))
    return paths
