"""Tests for the read-only API endpoints. All data is made up (synthetic)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from kubeopt.api.routes import recommendations as routes
from kubeopt.errors import DependencyUnavailableError
from kubeopt.main import app
from kubeopt.synthetic import generate_trace

MIB = 1024 * 1024
client = TestClient(app)


def serve(monkeypatch, table):
    monkeypatch.setattr(
        "kubeopt.api.routes.recommendations.load_table",
        lambda session, cluster, namespace, hours, workload: table,
    )


def test_strategies_are_listed():
    body = client.get("/api/v1/strategies").json()
    names = [s["name"] for s in body["strategies"]]
    assert names == ["baseline", "memory_p99"]
    assert body["strategies"][1]["memory_percentile"] == 0.99


def test_recommendations_return_rows(monkeypatch):
    serve(monkeypatch, generate_trace("steady", minutes=4320))
    response = client.get("/api/v1/recommendations", params={"namespace": "workloads"})
    assert response.status_code == 200
    body = response.json()
    assert body["synthetic"] is False
    assert body["strategy"] == "baseline"
    assert body["count"] == 1
    row = body["recommendations"][0]
    assert row["status"] == "ok"
    assert row["cpu_recommended_request_cores"] == pytest.approx(0.25)
    assert row["cpu_bound"] == "max_decrease"
    assert row["memory_recommended_request_mib"] == pytest.approx(192.0)


def test_namespace_is_required():
    assert client.get("/api/v1/recommendations").status_code == 422


def test_unknown_strategy_is_rejected(monkeypatch):
    serve(monkeypatch, generate_trace("steady"))
    response = client.get(
        "/api/v1/recommendations", params={"namespace": "w", "strategy": "magic"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_no_stored_data_gives_404(monkeypatch):
    serve(monkeypatch, generate_trace("steady").iloc[0:0])
    response = client.get("/api/v1/recommendations", params={"namespace": "w"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_strategy_changes_the_memory_number(monkeypatch):
    table = generate_trace("steady", workload="odd", minutes=4320)
    table.loc[100, "memory_usage_bytes"] = 1000.0 * MIB
    serve(monkeypatch, table)
    numbers = {}
    for name in ("baseline", "memory_p99"):
        body = client.get(
            "/api/v1/recommendations", params={"namespace": "w", "strategy": name}
        ).json()
        numbers[name] = body["recommendations"][0]["memory_recommended_request_mib"]
    assert numbers["baseline"] >= 1200.0
    assert numbers["memory_p99"] <= 200.0


def test_database_down_gives_503(monkeypatch):
    def broken(session, cluster, namespace, hours, workload):
        raise DependencyUnavailableError("database is unreachable")

    monkeypatch.setattr("kubeopt.api.routes.recommendations.load_table", broken)
    response = client.get("/api/v1/recommendations", params={"namespace": "w"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "dependency_unavailable"


def test_load_table_turns_database_errors_into_503_errors(monkeypatch):
    def broken(*args, **kwargs):
        raise OperationalError("select", {}, Exception("down"))

    monkeypatch.setattr(routes, "load_samples", broken)
    with pytest.raises(DependencyUnavailableError):
        routes.load_table(None, "c", "w", None, None)


def test_synthetic_replay_is_labelled_synthetic():
    response = client.get("/api/v1/replay", params={"synthetic": "true"})
    assert response.status_code == 200
    body = response.json()
    assert body["synthetic"] is True
    assert body["count"] == 8
    workloads = {row["workload"] for row in body["summary"]}
    assert workloads == {
        "synthetic-steady",
        "synthetic-spiky",
        "synthetic-periodic",
        "synthetic-growing",
    }


def test_replay_needs_a_namespace_unless_synthetic():
    response = client.get("/api/v1/replay")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_replay_of_stored_data_is_not_labelled_synthetic(monkeypatch):
    serve(monkeypatch, generate_trace("steady", minutes=4320))
    body = client.get("/api/v1/replay", params={"namespace": "w"}).json()
    assert body["synthetic"] is False
    assert body["count"] == 2


def test_missing_numbers_become_null(monkeypatch):
    serve(monkeypatch, generate_trace("steady", minutes=100))
    body = client.get("/api/v1/recommendations", params={"namespace": "w"}).json()
    row = body["recommendations"][0]
    assert row["status"] == "insufficient"
    assert row["cpu_recommended_request_cores"] is None
    assert row["cpu_action"] == "none"