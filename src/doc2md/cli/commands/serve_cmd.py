"""`doc2md serve` — launch the FastAPI service via uvicorn.

Lazy-imports `doc2md.api` and `uvicorn` so users without the `api` extra
installed never pay for them; we surface a clean error message instead.
"""

from __future__ import annotations

import warnings
from typing import Annotated

import typer

from doc2md.utils.errors import Doc2MdError


def serve_command(
    host: Annotated[str, typer.Option("--host", help="Bind interface.")] = "0.0.0.0",
    port: Annotated[int, typer.Option("--port", help="Listen port.")] = 8000,
    workers: Annotated[
        int,
        typer.Option(
            "--workers",
            min=1,
            help=(
                "Worker processes. KEEP AT 1 with the default in-memory job store: "
                "each worker gets its own InMemoryJobStore so jobs created on one "
                "worker are invisible to others. Use a shared store (e.g. Redis) "
                "before scaling up."
            ),
        ),
    ] = 1,
    reload: Annotated[bool, typer.Option("--reload", help="Auto-reload on code change.")] = False,
    log_level: Annotated[str, typer.Option("--log-level")] = "info",
) -> None:
    """Run the REST API server. Requires the `api` extra (FastAPI + uvicorn)."""
    try:
        import uvicorn
    except ImportError as exc:
        raise Doc2MdError(
            "uvicorn not installed; reinstall with the `api` extra: `uv pip install 'doc2md[api]'`"
        ) from exc

    if workers > 1:
        warnings.warn(
            f"--workers={workers} with the default InMemoryJobStore is unsafe: "
            "jobs are process-local and async polling will randomly miss them. "
            "Run with --workers 1 or wire a shared JobStore implementation.",
            stacklevel=1,
        )

    uvicorn.run(
        "doc2md.api.app:create_app",
        factory=True,
        host=host,
        port=port,
        workers=workers,
        reload=reload,
        log_level=log_level,
    )
