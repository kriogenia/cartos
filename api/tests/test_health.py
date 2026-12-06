from fastapi.testclient import TestClient

from cartos.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_local_origins_on_any_port() -> None:
    client = TestClient(create_app())
    for origin in ("http://localhost:5173", "http://127.0.0.1:5174", "http://localhost:8080"):
        response = client.get("/health", headers={"Origin": origin})
        assert response.headers["access-control-allow-origin"] == origin


def test_cors_rejects_other_origins() -> None:
    client = TestClient(create_app())
    response = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers
