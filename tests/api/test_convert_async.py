"""Tests for the async job pipeline.

TestClient runs BackgroundTasks synchronously after the response is
sent, so by the time we issue the next request the job has finished.
"""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient


def _fake_docx() -> bytes:
    return b"PK\x03\x04" + b"\x00" * 64


def _enqueue(client: TestClient, *, output_format: str = "md") -> dict[str, object]:
    resp = client.post(
        "/v1/convert/async",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": output_format},
    )
    assert resp.status_code == 202, resp.text
    return resp.json()


def test_async_endpoint_returns_job_id(client: TestClient) -> None:
    body = _enqueue(client)
    assert isinstance(body["job_id"], str) and len(body["job_id"]) >= 16
    assert body["status_url"].endswith(f"/v1/jobs/{body['job_id']}")
    assert body["result_url"].endswith(f"/v1/jobs/{body['job_id']}/result")


def test_async_job_completes_and_status_reflects(client: TestClient) -> None:
    job = _enqueue(client)
    resp = client.get(f"/v1/jobs/{job['job_id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "completed"
    assert body["engine"] == "markitdown"
    assert body["filename"].endswith("paper.docx")
    assert body["finished_at"] is not None
    assert body["confidence"] is not None and body["confidence"] >= 0.7


def test_async_md_result_downloadable(client: TestClient) -> None:
    job = _enqueue(client)
    resp = client.get(f"/v1/jobs/{job['job_id']}/result")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/markdown")
    assert "Paper" in resp.text


def test_async_bundle_returns_zip(client: TestClient) -> None:
    job = _enqueue(client, output_format="bundle")
    resp = client.get(f"/v1/jobs/{job['job_id']}/result")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/zip")
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        names = zf.namelist()
    assert any(n.endswith(".md") for n in names)


def test_async_json_result_downloadable(client: TestClient) -> None:
    job = _enqueue(client, output_format="json")
    resp = client.get(f"/v1/jobs/{job['job_id']}/result")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")


def test_unknown_job_returns_404(client: TestClient) -> None:
    resp = client.get("/v1/jobs/nonexistent")
    assert resp.status_code == 404


def test_result_for_unknown_job_returns_404(client: TestClient) -> None:
    resp = client.get("/v1/jobs/nonexistent/result")
    assert resp.status_code == 404


def test_async_unknown_format_rejected(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert/async",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "rtf"},
    )
    assert resp.status_code == 400


def test_async_oversized_upload_rejected(client: TestClient) -> None:
    big_blob = b"PK\x03\x04" + b"x" * (5 * 1024 * 1024)  # > 4MB cap
    resp = client.post(
        "/v1/convert/async",
        files={"file": ("huge.docx", io.BytesIO(big_blob), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 413


def test_async_failed_result_returns_409(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert/async",
        files={"file": ("notes.rtf", io.BytesIO(b"{\\rtf1}"), "application/rtf")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    status = client.get(f"/v1/jobs/{job_id}").json()
    assert status["status"] == "failed"
    assert status["error"]
    result = client.get(f"/v1/jobs/{job_id}/result")
    assert result.status_code == 409
