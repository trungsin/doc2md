"""Tests for POST /v1/convert (sync)."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient


def _fake_docx() -> bytes:
    return b"PK\x03\x04" + b"\x00" * 64


def test_sync_convert_returns_markdown_inline(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["filename"] == "paper.docx"
    assert body["engine"] == "markitdown"
    assert body["output_format"] == "md"
    assert "Paper" in body["markdown"]
    assert body["confidence"] >= 0.7
    assert body["duration_ms"] >= 0.0
    assert body["detected_format"] == "docx"


def test_sync_convert_rejects_bundle_format(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "bundle"},
    )
    assert resp.status_code == 400
    assert "use /convert/async" in resp.json()["detail"]


def test_sync_convert_unknown_format_rejected(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert",
        files={"file": ("paper.docx", io.BytesIO(_fake_docx()), "application/octet-stream")},
        data={"output_format": "rtf"},
    )
    assert resp.status_code == 400
    assert "unknown output_format" in resp.json()["detail"]


def test_sync_convert_oversized_upload_rejected(client: TestClient) -> None:
    # settings.max_sync_upload_bytes = 2MB → 3MB triggers rejection.
    big_blob = b"PK\x03\x04" + b"x" * (3 * 1024 * 1024)
    resp = client.post(
        "/v1/convert",
        files={"file": ("huge.docx", io.BytesIO(big_blob), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 413
    assert "exceeds" in resp.json()["detail"]


def test_sync_convert_unknown_extension_returns_415(client: TestClient) -> None:
    resp = client.post(
        "/v1/convert",
        files={"file": ("notes.rtf", io.BytesIO(b"{\\rtf1}"), "application/rtf")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 415
    assert "unsupported format" in resp.json()["detail"]
