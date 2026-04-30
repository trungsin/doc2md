"""Unit tests for InMemoryJobStore."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from doc2md.api.job_store import InMemoryJobStore


def test_create_assigns_unique_ids() -> None:
    store = InMemoryJobStore()
    a = store.create(filename="a.docx", output_format="md")
    b = store.create(filename="b.docx", output_format="md")
    assert a.job_id != b.job_id
    assert a.status == "pending"


def test_get_returns_none_for_unknown() -> None:
    assert InMemoryJobStore().get("nope") is None


def test_update_mutates_existing_record() -> None:
    store = InMemoryJobStore()
    rec = store.create(filename="a.docx", output_format="md")
    updated = store.update(rec.job_id, status="running", engine="markitdown")
    assert updated is not None and updated.status == "running"
    assert store.get(rec.job_id).status == "running"  # type: ignore[union-attr]


def test_update_unknown_returns_none() -> None:
    assert InMemoryJobStore().update("nope", status="running") is None


def test_cleanup_expired_removes_terminal_old_jobs() -> None:
    store = InMemoryJobStore()
    rec = store.create(filename="a.docx", output_format="md")
    store.update(
        rec.job_id,
        status="completed",
        finished_at=datetime.fromtimestamp(time.time() - 10_000, tz=UTC),
    )
    fresh = store.create(filename="b.docx", output_format="md")
    store.update(fresh.job_id, status="running")
    removed = store.cleanup_expired(max_age_seconds=3600)
    assert removed == 1
    assert store.get(rec.job_id) is None
    assert store.get(fresh.job_id) is not None  # running job preserved
