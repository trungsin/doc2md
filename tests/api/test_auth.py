"""X-API-Key auth gate."""

from __future__ import annotations

import io
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from doc2md.api.app import create_app
from doc2md.api.job_store import InMemoryJobStore
from doc2md.api.settings import ApiSettings


@pytest.fixture
def secured_client(api_workdir) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    settings = ApiSettings(workdir=api_workdir, api_key="s3cret")
    app = create_app(settings=settings, job_store=InMemoryJobStore())
    with TestClient(app) as c:
        yield c


def test_health_does_not_require_api_key(secured_client: TestClient) -> None:
    assert secured_client.get("/v1/health").status_code == 200


def test_convert_requires_api_key(secured_client: TestClient) -> None:
    resp = secured_client.post(
        "/v1/convert",
        files={"file": ("p.docx", io.BytesIO(b"PK\x03\x04"), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 401


def test_convert_accepts_correct_api_key(secured_client: TestClient) -> None:
    resp = secured_client.post(
        "/v1/convert",
        headers={"X-API-Key": "s3cret"},
        files={"file": ("p.docx", io.BytesIO(b"PK\x03\x04"), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 200


def test_convert_rejects_wrong_api_key(secured_client: TestClient) -> None:
    resp = secured_client.post(
        "/v1/convert",
        headers={"X-API-Key": "wrong"},
        files={"file": ("p.docx", io.BytesIO(b"PK\x03\x04"), "application/octet-stream")},
        data={"output_format": "md"},
    )
    assert resp.status_code == 401
