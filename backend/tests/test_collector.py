import httpx
import pytest

from kubeopt.collector import collect, workload_name
from kubeopt.prometheus_client import PrometheusClient

LABELS = {"namespace": "demo", "pod": "web-5d8f7c9b4-abcde", "container": "web"}

FULL = {
    "cpu_usage": [[60, "0.10"], [120, "0.20"]],
    "memory_usage": [[60, "1000"], [120, "2000"]],
    "cpu_request": [[60, "0.25"], [120, "0.25"]],
    "cpu_limit": [[60, "1"], [120, "1"]],
    "memory_request": [[60, "4096"], [120, "4096"]],
    "memory_limit": [[60, "8192"], [120, "8192"]],
}


def matrix(values):
    result = [{"metric": LABELS, "values": values}] if values else []
    return {"status": "success", "data": {"resultType": "matrix", "result": result}}


def pick(query):
    if "container_cpu_usage_seconds_total" in query:
        return "cpu_usage"
    if "container_memory_working_set_bytes" in query:
        return "memory_usage"
    kind = "request" if "resource_requests" in query else "limit"
    resource = "cpu" if 'resource="cpu"' in query else "memory"
    return resource + "_" + kind


def make_client(data):
    def handler(request):
        name = pick(request.url.params["query"])
        return httpx.Response(200, json=matrix(data.get(name, [])))

    return PrometheusClient(
        "http://prometheus.test", transport=httpx.MockTransport(handler)
    )


def test_collect_merges_everything_into_one_table():
    table = collect(make_client(FULL), "demo", 60, 120, 60)

    assert len(table) == 2
    assert list(table["workload"].unique()) == ["web"]
    first = table.iloc[0]
    assert first["timestamp"] == 60
    assert first["cpu_usage_cores"] == pytest.approx(0.10)
    assert first["memory_usage_bytes"] == pytest.approx(1000)
    assert first["cpu_request_cores"] == pytest.approx(0.25)
    assert first["cpu_limit_cores"] == pytest.approx(1)
    assert first["memory_request_bytes"] == pytest.approx(4096)
    assert first["memory_limit_bytes"] == pytest.approx(8192)


def test_collect_keeps_rows_when_limits_are_missing():
    data = {k: v for k, v in FULL.items() if k not in ("cpu_limit", "memory_limit")}

    table = collect(make_client(data), "demo", 60, 120, 60)

    assert len(table) == 2
    assert table["cpu_limit_cores"].isna().all()
    assert table["memory_limit_bytes"].isna().all()
    assert table["cpu_request_cores"].notna().all()


@pytest.mark.parametrize(
    "pod, expected",
    [
        ("steady-7f4fd6864c-vbm8v", "steady"),
        ("my-app-5d8f7c9b4-abcde", "my-app"),
        ("standalone", "standalone"),
        ("a-b", "a-b"),
    ],
)
def test_workload_name(pod, expected):
    assert workload_name(pod) == expected
