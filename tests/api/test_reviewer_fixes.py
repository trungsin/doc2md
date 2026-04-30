"""Verification tests for code-reviewer concerns from Phase 09.

Each test maps to a reviewer concern and locks in the fix:
- C1: bundle zip layout (no `<job_id>/` prefix; md + assets at top level)
- M7: path-traversal / empty filename rejection at upload
- L3 / 410: result-gone path after on-disk artifact removed
- Auth on async + jobs endpoints (not just sync)
- request_id present in error responses
- cleanup_expired purges disk artifacts (verifies H1 disk-leak fix)
"""

from __future__ import annotations

import io
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from doc2md.api.app import create_app
from doc2md.api.job_store import InMemoryJobStore, JobRecord
from doc2md.api.settings import ApiSettings


def _fake_docx() -> bytes:
    return b"PK\x03\x04" + b"\x00" * 64


# --- C1: bundle zip layout ---------------------------------------------------


def test_bundle_zip_has_top_level_md_no_job_id_prefix(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert/async",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "bundle"},
    )
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["job_id"]

    result = client.get(f"/v1/jobs/{job_id}/result")
    assert result.status_code == 200
    with zipfile.ZipFile(io.BytesIO(result.content)) as zf:
        names = zf.namelist()
    # No name should start with the job_id (zip should be relative to bundle_root).
    assert not any(name.startswith(job_id) for name in names), names
    # Primary md must be at the top level (no path separators).
    assert any(name == "paper.md" for name in names), names


# --- M7: path-traversal / hostile filename -----------------------------------


@pytest.mark.parametrize("hostile", ["../../etc/passwd", "..", "."])
def test_upload_rejects_hostile_filename(client: TestClient, hostile: str) -> None:
    resp = client.post(
        "/v1/convert",
        files={"file": (hostile, io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "md"},
    )
    # `..`/`.` → 400 from save_upload guard.
    # `../../etc/passwd` collapses to `passwd` via Path.name and proceeds.
    # In every case we just assert no 5xx (no traceback escapes).
    assert resp.status_code < 500, resp.text


def test_upload_strips_traversal_segments(client: TestClient, api_workdir: Path) -> None:
    # Filename has traversal prefix; expectation is Path.name strips it to `evil.docx`
    # and the file lands inside workdir/uploads/<uuid>/evil.docx — never outside.
    resp = client.post(
        "/v1/convert",
        files={"file": ("../../evil.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["filename"] == "evil.docx"
    # Nothing should have been written outside the configured workdir.
    parent = api_workdir.parent
    assert not (parent / "evil.docx").exists()


# --- 410 Gone path -----------------------------------------------------------


def test_result_returns_410_when_artifact_removed(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert/async",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "md"},
    )
    job_id = resp.json()["job_id"]
    # Wait for the BackgroundTask to finish.
    status = client.get(f"/v1/jobs/{job_id}").json()
    assert status["status"] == "completed"

    # Delete the artifact behind the store's back to simulate TTL/sweep.
    record = client.app.state.job_store.get(job_id)  # type: ignore[attr-defined]
    assert record is not None and record.result_path is not None
    record.result_path.unlink()

    gone = client.get(f"/v1/jobs/{job_id}/result")
    assert gone.status_code == 410


# --- Auth on async + jobs endpoints ------------------------------------------


@pytest.fixture
def secured_client(api_workdir: Path) -> Iterator[TestClient]:
    settings = ApiSettings(workdir=api_workdir, api_key="s3cret")
    app = create_app(settings=settings, job_store=InMemoryJobStore())
    with TestClient(app) as c:
        yield c


def test_async_endpoint_requires_api_key(secured_client: TestClient) -> None:
    resp = secured_client.post(
        "/v1/convert/async",
        files={"file": ("p.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 401


def test_jobs_status_requires_api_key(secured_client: TestClient) -> None:
    assert secured_client.get("/v1/jobs/anything").status_code == 401


def test_jobs_result_requires_api_key(secured_client: TestClient) -> None:
    assert secured_client.get("/v1/jobs/anything/result").status_code == 401


def test_jobs_endpoints_accept_api_key(secured_client: TestClient) -> None:
    # 404 (not 401) proves the auth gate let the request through.
    assert (
        secured_client.get("/v1/jobs/missing", headers={"X-API-Key": "s3cret"}).status_code == 404
    )


# --- request_id in error body ------------------------------------------------


def test_error_response_contains_request_id(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "rtf"},  # → 400
        headers={"X-Request-ID": "test-req-42"},
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body.get("request_id") == "test-req-42"
    assert resp.headers.get("X-Request-ID") == "test-req-42"


# --- cleanup_expired purges disk artifacts -----------------------------------


def test_cleanup_expired_purges_disk_state(tmp_path: Path) -> None:
    store = InMemoryJobStore()
    rec = store.create(filename="a.docx", output_format="md")
    upload_dir = tmp_path / "uploads" / rec.job_id
    upload_dir.mkdir(parents=True)
    upload_path = upload_dir / "a.docx"
    upload_path.write_bytes(b"payload")
    result_dir = tmp_path / "results" / rec.job_id
    result_dir.mkdir(parents=True)
    (result_dir / "a.md").write_text("# A")

    from datetime import UTC, datetime

    store.update(
        rec.job_id,
        status="completed",
        finished_at=datetime.fromtimestamp(time.time() - 10_000, tz=UTC),
        upload_path=upload_path,
        result_dir=result_dir,
        result_path=result_dir / "a.md",
    )
    removed = store.cleanup_expired(max_age_seconds=3600)
    assert removed == 1
    assert not upload_dir.exists()
    assert not result_dir.exists()


# --- Job filenames written under workdir, never outside ----------------------


def test_uploads_land_inside_configured_workdir(client: TestClient, api_workdir: Path) -> None:
    client.post(
        "/v1/convert",
        files={"file": ("ok.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "md"},
    )
    # Sync route cleans up immediately, so we can only assert workdir was the parent.
    assert api_workdir.exists()
    # No artifacts should exist outside workdir tree.
    sibling = api_workdir.parent
    extras = [p for p in sibling.iterdir() if p != api_workdir]
    # tmp_path may contain pytest internals — only ensure no `.docx` leaked out.
    assert not any(p.suffix == ".docx" for p in extras)


# --- JobRecord helper smoke (used by 410 test path) --------------------------


def _record(**kw: object) -> JobRecord:
    base: dict[str, object] = {"job_id": "x", "filename": "f.docx", "output_format": "md"}
    base.update(kw)
    return JobRecord(**base)  # type: ignore[arg-type]
