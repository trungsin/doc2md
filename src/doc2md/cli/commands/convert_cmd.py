"""`doc2md convert` — single file or batch directory conversion.

Batch errors are isolated per-file so one bad input doesn't abort the run.
Use `--strict` to fail-fast on the first error.
"""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Annotated, cast

import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    TextColumn,
    TimeElapsedColumn,
)

from doc2md.api_lib import ConvertResult, OutputFormat, convert, ensure_default_engines_registered

console = Console()

_SUPPORTED_SUFFIXES: frozenset[str] = frozenset(
    {".docx", ".xlsx", ".pptx", ".html", ".csv", ".pdf", ".png", ".jpg", ".jpeg"}
)


def convert_command(
    source: Annotated[Path, typer.Argument(help="Input file or directory.")],
    output_dir: Annotated[
        Path, typer.Option("--output-dir", "-o", help="Where to write outputs.")
    ] = Path("./out"),
    output_format: Annotated[
        str, typer.Option("--format", "-f", help="md | bundle | json | all")
    ] = "md",
    engine: Annotated[
        str | None, typer.Option("--engine", help="Force engine (markitdown|docling|mineru).")
    ] = None,
    recursive: Annotated[
        bool, typer.Option("--recursive", "-r", help="Recurse into subdirectories.")
    ] = False,
    workers: Annotated[
        int, typer.Option("--workers", "-w", min=1, help="Parallelism for batch conversion.")
    ] = 1,
    chunk_max_tokens: Annotated[int, typer.Option("--chunk-tokens", min=32)] = 512,
    confidence_threshold: Annotated[float, typer.Option("--confidence", min=0.0, max=1.0)] = 0.7,
    strict: Annotated[bool, typer.Option("--strict", help="Abort batch on first failure.")] = False,
    force: Annotated[bool, typer.Option("--force", help="Overwrite non-empty output_dir.")] = False,
    no_gpu: Annotated[
        bool,
        typer.Option("--no-gpu", help="Skip GPU-only engines (MinerU); use Docling/MarkItDown."),
    ] = False,
) -> None:
    """Convert one file or every supported file under a directory."""
    sources = list(_collect_sources(source, recursive=recursive))
    if not sources:
        console.print(f"[red]No supported files found at[/red] {source}")
        raise typer.Exit(code=2)

    output_dir = output_dir.expanduser().resolve()
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        console.print(
            f"[red]Output directory not empty:[/red] {output_dir}\nUse [bold]--force[/bold] to override."
        )
        raise typer.Exit(code=2)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Pre-register so pool workers don't race on first-touch registration.
    ensure_default_engines_registered()

    if len(sources) > 1:
        stems = [s.stem for s in sources]
        if len(set(stems)) != len(stems):
            console.print(
                "[red]Output stem collision detected:[/red] multiple inputs share a base name. "
                "Outputs would overwrite each other. Rename inputs or run separately."
            )
            raise typer.Exit(code=2)

    fmt = cast(OutputFormat, output_format)
    failures: list[tuple[Path, str]] = []
    successes: list[ConvertResult] = []

    with Progress(
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        task_id = progress.add_task("converting", total=len(sources))

        def _run(src: Path) -> tuple[Path, ConvertResult | Exception]:
            try:
                return src, convert(
                    src,
                    output_format=fmt,
                    output_dir=output_dir,
                    engine=engine,
                    chunk_max_tokens=chunk_max_tokens,
                    confidence_threshold=confidence_threshold,
                    disable_gpu_engines=no_gpu,
                )
            except Exception as exc:
                return src, exc

        results: list[tuple[Path, ConvertResult | Exception]]
        if workers == 1:
            results = [_run(s) for s in sources]
        else:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [executor.submit(_run, s) for s in sources]
                results = [f.result() for f in as_completed(futures)]

        for src, outcome in results:
            if isinstance(outcome, Exception):
                failures.append((src, str(outcome)))
                console.print(f"[red]✗[/red] {src}: {outcome}")
                if strict:
                    raise typer.Exit(code=1)
            else:
                successes.append(outcome)
                console.print(
                    f"[green]✓[/green] {src.name} → {outcome.engine_used} "
                    f"(confidence={outcome.confidence:.2f})"
                )
            progress.advance(task_id)

    console.print(f"\n[bold]Done.[/bold] {len(successes)} succeeded, {len(failures)} failed.")
    if failures:
        raise typer.Exit(code=1)


def _collect_sources(source: Path, *, recursive: bool) -> Iterator[Path]:
    """Yield supported files under `source`, deterministic order (sorted)."""
    source = source.expanduser().resolve()
    if source.is_file():
        yield source
        return
    if not source.is_dir():
        return
    pattern = "**/*" if recursive else "*"
    for path in sorted(source.glob(pattern)):
        if path.is_file() and path.suffix.lower() in _SUPPORTED_SUFFIXES:
            yield path
