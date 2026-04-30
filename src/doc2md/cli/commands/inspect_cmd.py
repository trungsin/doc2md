"""`doc2md inspect` — show the routing decision without converting."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from doc2md.core.router import Router

console = Console()


def inspect_command(
    source: Annotated[Path, typer.Argument(help="File to analyze.")],
    engine: Annotated[
        str | None, typer.Option("--engine", help="Force engine — bypass routing rules.")
    ] = None,
) -> None:
    """Print the routing decision for a file as pretty JSON."""
    src = source.expanduser().resolve()
    if not src.exists():
        console.print(f"[red]Not found:[/red] {src}")
        raise typer.Exit(code=2)

    decision = Router().detect(src, force_engine=engine)
    console.print_json(decision.model_dump_json())
