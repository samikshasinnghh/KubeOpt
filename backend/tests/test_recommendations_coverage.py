import pandas as pd
import pytest

from kubeopt.recommendations import build_recommendations

MIB = 1024 * 1024
TABLE_COLUMNS = [
    "timestamp",
    "namespace",
    "pod",
    "container",
    "workload",
    "cpu_usage_cores",
    "memory_usage_bytes",
    "cpu_request_cores",
    "cpu_limit_cores",
    "memory_request_bytes",
    "memory_limit_bytes",
]
# One recorded minute in five over about 60 hours: coverage about 20%, status 'limited'.
SPARSE_MINUTES = list(range(0, 3600, 5))


def make_table(workload, minutes):
    rows = [
        {
            "timestamp": float(m * 60),
            "namespace": "workloads",
            "pod": workload + "-pod",
            "container": "app",
            "workload": workload,
            "cpu_usage_cores": 0.2,
            "memory_usage_bytes": float(100 * MIB),
            "cpu_request_cores": 0.5,
            "cpu_limit_cores": 1.0,
            "memory_request_bytes": float(256 * MIB),
            "memory_limit_bytes": float(512 * MIB),
        }
        for m in minutes
    ]
    return pd.DataFrame(rows, columns=TABLE_COLUMNS)


def test_low_coverage_waits_on_every_change():
    row = build_recommendations(make_table("sparse", SPARSE_MINUTES)).iloc[0]
    assert row["status"] == "limited"
    # The numbers are still shown for information
    assert row["cpu_recommended_request_cores"] == pytest.approx(0.25)
    assert row["memory_recommended_request_mib"] == pytest.approx(192.0)
    assert row["cpu_action"] == "wait"
    assert row["memory_action"] == "wait"
    assert "only 20% of the minutes" in row["caveats"]
    assert "Memory decrease not advised" not in row["caveats"]


def test_coverage_threshold_can_be_lowered():
    table = make_table("sparse", SPARSE_MINUTES)
    row = build_recommendations(table, min_coverage_to_act=0.10).iloc[0]
    assert row["cpu_action"] == "decrease"
    assert row["memory_action"] == "wait"
    assert "No action advised yet" not in row["caveats"]
