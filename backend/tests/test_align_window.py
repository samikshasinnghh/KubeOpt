import httpx

from kubeopt.collector import align_window, collect
from kubeopt.prometheus_client import PrometheusClient


def test_align_rounds_both_ends_down_to_whole_minutes():
    assert align_window(1797367418.883, 1797367838.883, 60) == (
        1797367380,
        1797367800,
    )


def test_align_leaves_aligned_times_alone():
    assert align_window(120, 180, 60) == (120, 180)


def test_two_runs_in_the_same_minute_get_the_same_window():
    assert align_window(1000.1, 1100.2, 60) == align_window(1000.9, 1100.9, 60)


def test_collect_asks_prometheus_for_the_aligned_window():
    seen = {}

    def handler(request):
        seen["start"] = request.url.params["start"]
        seen["end"] = request.url.params["end"]
        body = {
            "status": "success",
            "data": {
                "resultType": "matrix",
                "result": [
                    {
                        "metric": {
                            "namespace": "demo",
                            "pod": "web-5d8f7c9b4-abcde",
                            "container": "web",
                        },
                        "values": [[60, "1"]],
                    }
                ],
            },
        }
        return httpx.Response(200, json=body)

    client = PrometheusClient(
        "http://prometheus.test", transport=httpx.MockTransport(handler)
    )
    collect(client, "demo", 100.7, 220.3, 60)

    assert seen["start"] == "60"
    assert seen["end"] == "180"
