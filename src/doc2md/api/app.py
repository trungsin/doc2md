"""FastAPI app factory.

Construction is deferred behind `create_app()` so tests can pass a custom
`ApiSettings` (sandboxed workdir, no API key, etc.) without monkeypatching
module-level state. Lifespan preloads engine adapters so the first
request doesn't pay registration latency, and runs a periodic sweep that
deletes expired jobs + their on-disk artifacts.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from fastapi import FastAPI

from doc2md import __version__
from doc2md.api.job_store import InMemoryJobStore, JobStore
from doc2md.api.middleware import RequestIdMiddleware, install_error_handlers
from doc2md.api.routes import convert as convert_routes
from doc2md.api.routes import health as health_routes
from doc2md.api.routes import jobs as jobs_routes
from doc2md.api.settings import ApiSettings, get_default_settings
from doc2md.api_lib import ensure_default_engines_registered
from doc2md.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)

_API_PREFIX = "/v1"


def create_app(
    *,
    settings: ApiSettings | None = None,
    job_store: JobStore | None = None,
) -> FastAPI:
    """Build a fully wired FastAPI instance."""
    settings = settings or get_default_settings()
    # 0o700 so per-job uploads aren't world-readable on shared hosts.
    settings.workdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        settings.workdir.chmod(0o700)
    except OSError:
        logger.warning("could not chmod workdir", extra={"workdir": str(settings.workdir)})
    configure_logging(level="INFO")

    app = FastAPI(
        title="doc2md",
        version=__version__,
        description="Smart-router multi-engine document → Markdown service.",
        lifespan=_build_lifespan(),
    )
    app.state.settings = settings
    app.state.job_store = job_store or InMemoryJobStore()

    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)

    app.include_router(health_routes.router, prefix=_API_PREFIX)
    app.include_router(convert_routes.router, prefix=_API_PREFIX)
    app.include_router(jobs_routes.router, prefix=_API_PREFIX)

    return app


def _build_lifespan() -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            ensure_default_engines_registered()
        except Exception:
            logger.exception("failed to register engines at startup")

        sweeper = asyncio.create_task(
            _run_cleanup_loop(
                store=app.state.job_store,
                ttl_seconds=app.state.settings.job_ttl_seconds,
                interval_seconds=app.state.settings.cleanup_interval_seconds,
            ),
            name="doc2md-cleanup-sweeper",
        )
        try:
            yield
        finally:
            sweeper.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await sweeper

    return lifespan


async def _run_cleanup_loop(
    *,
    store: JobStore,
    ttl_seconds: float,
    interval_seconds: float,
) -> None:
    """Periodic sweep that drops expired jobs + their disk artifacts."""
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            removed = await asyncio.to_thread(
                store.cleanup_expired,
                max_age_seconds=ttl_seconds,
            )
            if removed:
                logger.info("cleanup sweep removed expired jobs", extra={"count": removed})
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("cleanup sweep failed; will retry next interval")
