"""Health endpoint test."""

from fastapi.testclient import TestClient

from pipelinepulse.main import app


def test_health_returns_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"]
    assert "environment" in body
