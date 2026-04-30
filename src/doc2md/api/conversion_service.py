"""HTTP-flavored wrappers around `api_lib.convert`.

The routes module deals only in (UploadFile, settings) → response shapes;
all the per-job filesystem orchestration lives here so it can be reused
between the sync and async endpoints and stays unit-testable.
"""

from __future__ import annotations

import shutil
import time
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from fastapi import UploadFile

from doc2md.api.job_store import JobRecord, JobStore
from doc2md.api.settings import ApiSettings
from doc2md.api_lib import ConvertResult, OutputFormat, convert
from doc2md.utils.errors import Doc2MdError
from doc2md.utils.logging import get_logger

logger = get_logger(__name__)


class UploadTooLargeError(Doc2MdError):
    """Upload exceeds the configured byte limit for the chosen endpoint."""


def save_upload(
    upload: UploadFile,
    *,
    workdir: Path,
    max_bytes: int,
) -> Path:
    """Persist an UploadFile under `workdir/uploads/<uuid>/<original-name>`.

    Streams in 1MB chunks and aborts (deletes partial file) if `max_bytes`
    would be exceeded — defends against the trivial DoS of POSTing huge
    bodies at sync endpoints.
    """
    raw = (upload.filename or "upload.bin").replace("\x00", "")
    safe_name = Path(raw).name.strip()
    if not safe_name or safe_name in {".", ".."}:
        raise Doc2MdError("invalid or empty upload filename")
    dest_dir = workdir / "uploads" / uuid.uuid4().hex
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / safe_name

    size = 0
    chunk_size = 1024 * 1024
    try:
        with dest.open("wb") as f:
            while True:
                chunk = upload.file.read(chunk_size)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise UploadTooLargeError(
                        f"upload exceeds {max_bytes} bytes (received >{size})"
                    )
                f.write(chunk)
    except BaseException:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise
    finally:
        upload.file.close()

    return dest


def run_convert(
    src: Path,
    *,
    settings: ApiSettings,
    output_format: OutputFormat,
    output_dir: Path,
) -> ConvertResult:
    """Sync conversion wrapper — no async/threadpool magic; callers handle that."""
    output_dir.mkdir(parents=True, exist_ok=True)
    return convert(
        src,
        output_format=output_format,
        output_dir=output_dir,
        chunk_max_tokens=settings.default_chunk_max_tokens,
        confidence_threshold=settings.default_confidence_threshold,
    )


def primary_output_path(result: ConvertResult, output_format: OutputFormat) -> Path:
    """The single artifact GET /result should stream.

    For `bundle`, we zip the bundle dir on demand; the result_path is the
    zip we just created. For `md` / `json`, `result.output_paths[0]` is it.
    """
    paths = result.output_paths
    if not paths:
        raise Doc2MdError("convert returned no output paths")
    if output_format == "bundle":
        return _zip_bundle(paths[0])
    return paths[0]


def _zip_bundle(md_path: Path) -> Path:
    """Zip `md_path` + sibling `*_assets/` dir → returns zip path.

    Writes the zip *inside* the per-job result dir so concurrent jobs with
    identical filenames can never race on the same path. Arcnames are
    rooted at `bundle_root` so clients see `<stem>.md` and
    `<stem>_assets/...` at the zip top level (no `<job_id>/` prefix).
    """
    bundle_root = md_path.parent
    stem = md_path.stem
    zip_path = bundle_root / f"{stem}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(bundle_root.rglob("*")):
            if path.is_file() and path != zip_path:
                zf.write(path, arcname=path.relative_to(bundle_root))
    return zip_path


def execute_async_job(
    job_id: str,
    *,
    store: JobStore,
    settings: ApiSettings,
    output_format: OutputFormat,
) -> None:
    """Run a queued job to completion, mutating its JobRecord in place.

    Designed to be safe for any executor: BackgroundTasks, ThreadPoolExecutor,
    or a future Celery worker. No FastAPI/Request access here.
    """
    record = store.get(job_id)
    if record is None or record.upload_path is None or record.result_dir is None:
        logger.warning("async worker: missing job state", extra={"job_id": job_id})
        return

    store.update(
        job_id,
        status="running",
        started_at=datetime.now(UTC),
    )
    started = time.perf_counter()
    try:
        result = run_convert(
            record.upload_path,
            settings=settings,
            output_format=output_format,
            output_dir=record.result_dir,
        )
        primary = primary_output_path(result, output_format)
        store.update(
            job_id,
            status="completed",
            finished_at=datetime.now(UTC),
            engine=result.engine_used,
            confidence=result.confidence,
            duration_ms=(time.perf_counter() - started) * 1000,
            result_path=primary,
        )
    except Exception as exc:  # boundary code: log + record, never propagate
        logger.exception("async job failed", extra={"job_id": job_id})
        store.update(
            job_id,
            status="failed",
            finished_at=datetime.now(UTC),
            error=f"{type(exc).__name__}: {exc}",
            duration_ms=(time.perf_counter() - started) * 1000,
        )


def prepare_async_job(
    upload: UploadFile,
    *,
    settings: ApiSettings,
    output_format: OutputFormat,
    store: JobStore,
) -> JobRecord:
    """Save upload + reserve a result dir + create the JobRecord."""
    upload_path = save_upload(
        upload,
        workdir=settings.workdir,
        max_bytes=settings.max_async_upload_bytes,
    )
    record = store.create(
        filename=upload_path.name,
        output_format=output_format,
    )
    result_dir = settings.workdir / "results" / record.job_id
    result_dir.mkdir(parents=True, exist_ok=True)
    store.update(
        record.job_id,
        upload_path=upload_path,
        result_dir=result_dir,
    )
    refreshed = store.get(record.job_id)
    return cast(JobRecord, refreshed)
