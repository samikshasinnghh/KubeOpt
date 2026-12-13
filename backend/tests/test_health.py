from fastapi.testclient import TestClient

from kubeopt.errors import DependencyUnavailableError
from kubeopt.main import app

client = TestClient(app)


def test_health_is_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_when_database_is_up(monkeypatch):
    monkeypatch.setattr("kubeopt.api.routes.health.check_database", lambda: None)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_ready_returns_503_when_database_is_down(monkeypatch):
    def broken():
        raise DependencyUnavailableError("database is unreachable")

    monkeypatch.setattr("kubeopt.api.routes.health.check_database", broken)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "dependency_unavailable"
