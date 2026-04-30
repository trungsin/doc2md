"""In-process job store — stateful per-process registry of async conversions.

Default implementation uses a dict + threading.Lock; threadsafe with both
asyncio (FastAPI) and the threadpool BackgroundTasks executor. The
Protocol leaves room for a Redis-backed impl behind an env-var switch
without changing call sites.

Stored job state is deliberately small (status + a few timestamps + the
output paths); large outputs live on disk under `result_dir`. The
`cleanup_expired` sweep deletes both the in-memory record AND the
on-disk artifacts so the seam stays clean for the future Redis impl.
"""

from __future__ import annotations

import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol

from doc2md.utils.logging import get_logger

logger = get_logger(__name__)

JobStatus = Literal["pending", "running", "completed", "failed"]


@dataclass
class JobRecord:
    """One async conversion job. Mutable; updated in place by the worker."""

    job_id: str
    filename: str
    output_format: str
    status: JobStatus = "pending"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    finished_at: datetime | None = None
    engine: str | None = None
    confidence: float | None = None
    duration_ms: float | None = None
    error: str | None = None
    # Filesystem location of conversion artifacts (md / bundle / json).
    result_dir: Path | None = None
    # Path of the primary output file the GET /result endpoint should stream.
    result_path: Path | None = None
    # Path of the source upload (kept until job TTL expires).
    upload_path: Path | None = None


_UPDATABLE_FIELDS: frozenset[str] = frozenset(
    f.name for f in fields(JobRecord) if f.name != "job_id"
)


class JobStore(Protocol):
    def create(self, filename: str, output_format: str) -> JobRecord: ...
    def get(self, job_id: str) -> JobRecord | None: ...
    def update(self, job_id: str, **fields: object) -> JobRecord | None: ...
    def list_all(self) -> list[JobRecord]: ...
    def cleanup_expired(self, *, max_age_seconds: float) -> int: ...


class InMemoryJobStore:
    """Default JobStore — dict + lock. Process-local, lost on restart."""

    def __init__(self) -> None:
        self._records: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create(self, filename: str, output_format: str) -> JobRecord:
        record = JobRecord(
            job_id=uuid.uuid4().hex,
            filename=filename,
            output_format=output_format,
        )
        with self._lock:
            self._records[record.job_id] = record
        return record

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._records.get(job_id)

    def update(self, job_id: str, **changes: object) -> JobRecord | None:
        unknown = set(changes) - _UPDATABLE_FIELDS
        if unknown:
            raise ValueError(f"unknown JobRecord fields: {sorted(unknown)}")
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                return None
            for key, value in changes.items():
                setattr(record, key, value)
            return record

    def list_all(self) -> list[JobRecord]:
        with self._lock:
            return list(self._records.values())

    def cleanup_expired(self, *, max_age_seconds: float) -> int:
        """Drop terminal jobs older than `max_age_seconds` + their disk state."""
        cutoff = time.time() - max_age_seconds
        with self._lock:
            expired = [
                rec
                for rec in self._records.values()
                if rec.status in {"completed", "failed"}
                and rec.finished_at is not None
                and rec.finished_at.timestamp() < cutoff
            ]
            for rec in expired:
                self._records.pop(rec.job_id, None)
        for rec in expired:
            _purge_disk(rec)
        return len(expired)


def _purge_disk(record: JobRecord) -> None:
    """Best-effort delete of upload + result directories for a job."""
    for path in (record.result_dir, record.upload_path):
        if path is None:
            continue
        try:
            target = path if path.is_dir() else path.parent
            shutil.rmtree(target, ignore_errors=True)
        except OSError:
            logger.exception("failed to purge job disk artifacts", extra={"job_id": record.job_id})
