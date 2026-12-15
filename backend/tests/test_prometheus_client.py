import httpx
import pytest

from kubeopt.prometheus_client import PrometheusClient, PrometheusError

MATRIX = {
    "status": "success",
    "data": {
        "resultType": "matrix",
        "result": [
            {"metric": {"pod": "web-1"}, "values": [[100, "1.5"], [160, "2.5"]]}
        ],
    },
}


def make_client(handler):
    return PrometheusClient(
        "http://prometheus.test", transport=httpx.MockTransport(handler)
    )


def test_query_range_returns_samples():
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["step"] = request.url.params["step"]
        return httpx.Response(200, json=MATRIX)

    samples = make_client(handler).query_range("up", 100, 160, 60)

    assert seen["path"] == "/api/v1/query_range"
    assert seen["step"] == "60"
    assert len(samples) == 2
    assert samples[0].labels == {"pod": "web-1"}
    assert samples[0].timestamp == 100.0
    assert samples[1].value == 2.5


def test_error_status_raises():
    def handler(request):
        return httpx.Response(200, json={"status": "error", "error": "bad query"})

    with pytest.raises(PrometheusError):
        make_client(handler).query_range("up", 0, 60, 60)


def test_http_error_raises():
    def handler(request):
        return httpx.Response(500, text="boom")

    with pytest.raises(PrometheusError):
        make_client(handler).query_range("up", 0, 60, 60)


def test_unreachable_server_raises():
    def handler(request):
        raise httpx.ConnectError("connection refused")

    with pytest.raises(PrometheusError):
        make_client(handler).query_range("up", 0, 60, 60)


def test_non_json_answer_raises():
    def handler(request):
        return httpx.Response(200, text="not json")

    with pytest.raises(PrometheusError):
        make_client(handler).query_range("up", 0, 60, 60)
