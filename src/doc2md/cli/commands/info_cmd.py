"""`doc2md engines` and `doc2md formats` — discoverability commands."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from doc2md.api_lib import ensure_default_engines_registered
from doc2md.engines.base import list_engines

console = Console()

_FORMAT_DESCRIPTIONS: dict[str, str] = {
    "md": "Single self-contained .md file (images base64-embedded).",
    "bundle": ".md plus a sibling {stem}_assets/ folder of extracted images.",
    "json": "RAG-ready JSON: source metadata, full markdown, structure-aware chunks, asset list.",
    "all": "Write all three formats side-by-side.",
}


def engines_command() -> None:
    """List registered engines with their supported formats and GPU flag."""
    ensure_default_engines_registered()

    table = Table(title="doc2md engines")
    table.add_column("Engine", style="bold cyan")
    table.add_column("Formats")
    table.add_column("Requires GPU", justify="center")

    for adapter in list_engines():
        formats = ", ".join(sorted(adapter.supported_formats))
        gpu = "yes" if adapter.requires_gpu else "no"
        table.add_row(adapter.name, formats, gpu)

    console.print(table)


def formats_command() -> None:
    """List output formats with one-line descriptions."""
    table = Table(title="doc2md output formats")
    table.add_column("Format", style="bold cyan")
    table.add_column("Description")
    for fmt, desc in _FORMAT_DESCRIPTIONS.items():
        table.add_row(fmt, desc)
    console.print(table)
