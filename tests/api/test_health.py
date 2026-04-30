"""Tests for /v1/health, /v1/ready, /v1/engines."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient) -> None:
    resp = client.get("/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "version" in body


def test_ready_lists_registered_engines(client: TestClient) -> None:
    resp = client.get("/v1/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert set(body["engines"]) == {"markitdown", "docling", "mineru"}


def test_engines_returns_supported_formats(client: TestClient) -> None:
    resp = client.get("/v1/engines")
    assert resp.status_code == 200
    body = resp.json()
    by_name = {e["name"]: e for e in body["engines"]}
    assert ".pdf" in by_name["docling"]["supported_formats"]
    assert by_name["mineru"]["requires_gpu"] is True
    assert by_name["markitdown"]["requires_gpu"] is False


def test_request_id_propagates(client: TestClient) -> None:
    resp = client.get("/v1/health", headers={"X-Request-ID": "abc-123"})
    assert resp.headers.get("X-Request-ID") == "abc-123"


def test_request_id_generated_when_missing(client: TestClient) -> None:
    resp = client.get("/v1/health")
    assert resp.headers.get("X-Request-ID")
