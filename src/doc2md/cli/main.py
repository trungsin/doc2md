"""Typer app — wires up all `doc2md <cmd>` subcommands."""

from __future__ import annotations

import typer

from doc2md import __version__
from doc2md.cli.commands.convert_cmd import convert_command
from doc2md.cli.commands.info_cmd import engines_command, formats_command
from doc2md.cli.commands.inspect_cmd import inspect_command
from doc2md.cli.commands.serve_cmd import serve_command

app = typer.Typer(
    name="doc2md",
    help="Convert Word/Excel/PDF to Markdown via smart-router multi-engine pipeline.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def _root() -> None:
    """Group anchor so subcommands resolve as `doc2md <cmd>`."""


@app.command()
def version() -> None:
    """Print the installed doc2md version."""
    typer.echo(__version__)


app.command(name="convert", help="Convert a file or directory to markdown.")(convert_command)
app.command(name="inspect", help="Show the routing decision for a file.")(inspect_command)
app.command(name="engines", help="List registered conversion engines.")(engines_command)
app.command(name="formats", help="List available output formats.")(formats_command)
app.command(name="serve", help="Run the REST API server (requires the `api` extra).")(serve_command)


if __name__ == "__main__":
    app()
