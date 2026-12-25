from fastapi.testclient import TestClient

from kubeopt.main import create_app


def test_dashboard_page_is_served():
    response = TestClient(create_app()).get("/dashboard")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Recommendation only" in response.text
