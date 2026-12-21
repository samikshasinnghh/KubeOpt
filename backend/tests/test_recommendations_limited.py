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
# 1500 recorded minutes over about 28 hours with a 200 minute gap: status 'limited'.
LIMITED_MINUTES = list(range(0, 800)) + list(range(1000, 1700))


def make_table(workload, minutes, mem_mib=100, mem_req_mib=256):
    rows = [
        {
            "timestamp": float(m * 60),
            "namespace": "workloads",
            "pod": workload + "-pod",
            "container": "app",
            "workload": workload,
            "cpu_usage_cores": 0.2,
            "memory_usage_bytes": float(mem_mib * MIB),
            "cpu_request_cores": 0.5,
            "cpu_limit_cores": 1.0,
            "memory_request_bytes": float(mem_req_mib * MIB),
            "memory_limit_bytes": float(512 * MIB),
        }
        for m in minutes
    ]
    return pd.DataFrame(rows, columns=TABLE_COLUMNS)


def test_limited_row_waits_instead_of_lowering_memory():
    row = build_recommendations(make_table("gamma", LIMITED_MINUTES)).iloc[0]
    assert row["status"] == "limited"
    # 100 MiB x 1.2 = 120 -> 128, raised to 192 by the 30% decrease limit on 256
    assert row["memory_recommended_request_mib"] == pytest.approx(192.0)
    assert row["memory_action"] == "wait"
    assert "Memory decrease not advised" in row["caveats"]
    # CPU is not affected by the rule
    assert row["cpu_action"] == "decrease"


def test_limited_row_may_still_raise_memory():
    table = make_table("gamma", LIMITED_MINUTES, mem_req_mib=64)
    row = build_recommendations(table).iloc[0]
    assert row["status"] == "limited"
    assert row["memory_action"] == "increase"
    assert "Memory decrease not advised" not in row["caveats"]
