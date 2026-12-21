import math

import pandas as pd
import pytest

from kubeopt.recommendations import COLUMNS, build_recommendations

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


def make_table(workload, minutes, cpu=0.2, mem_mib=100, cpu_req=0.5, mem_req_mib=256):
    rows = [
        {
            "timestamp": float(m * 60),
            "namespace": "workloads",
            "pod": workload + "-pod",
            "container": "app",
            "workload": workload,
            "cpu_usage_cores": cpu,
            "memory_usage_bytes": float(mem_mib * MIB),
            "cpu_request_cores": cpu_req,
            "cpu_limit_cores": 1.0,
            "memory_request_bytes": float(mem_req_mib * MIB),
            "memory_limit_bytes": float(512 * MIB),
        }
        for m in minutes
    ]
    return pd.DataFrame(rows, columns=TABLE_COLUMNS)


def test_ok_workload_gets_numbers_and_actions():
    result = build_recommendations(make_table("alpha", range(1500)))
    row = result.iloc[0]
    assert row["status"] == "ok"
    # CPU: 0.2 x 1.15 = 0.23, but the 50% decrease limit on a request of 0.5
    # raises it to 0.25 -> -50%
    assert row["cpu_recommended_request_cores"] == pytest.approx(0.25)
    assert row["cpu_change_pct"] == pytest.approx(-50.0)
    assert row["cpu_action"] == "decrease"
    # Memory: 100 MiB x 1.2 = 120, rounded up to 128, but the 30% decrease limit
    # on a request of 256 gives 179.2, rounded up to 192 -> -25%
    assert row["memory_recommended_request_mib"] == pytest.approx(192.0)
    assert row["memory_change_pct"] == pytest.approx(-25.0)
    assert row["memory_action"] == "decrease"
    assert "one minute apart" in row["caveats"]


def test_insufficient_workload_gets_no_numbers():
    result = build_recommendations(make_table("beta", range(100)))
    row = result.iloc[0]
    assert row["status"] == "insufficient"
    assert row["reasons"] != ""
    assert math.isnan(row["cpu_recommended_request_cores"])
    assert math.isnan(row["memory_recommended_request_mib"])
    assert row["cpu_action"] == "none"
    assert row["memory_action"] == "none"
    assert "not enough history" in row["caveats"]


def test_limited_workload_gets_numbers_with_low_confidence():
    minutes = list(range(0, 800)) + list(range(1000, 1700))
    result = build_recommendations(make_table("gamma", minutes))
    row = result.iloc[0]
    assert row["status"] == "limited"
    assert row["cpu_recommended_request_cores"] == pytest.approx(0.25)
    assert "Low confidence" in row["caveats"]


def test_workloads_are_separate_rows():
    table = pd.concat(
        [make_table("alpha", range(1500)), make_table("beta", range(100))],
        ignore_index=True,
    )
    result = build_recommendations(table)
    assert list(result["workload"]) == ["alpha", "beta"]
    assert list(result["cpu_action"]) == ["decrease", "none"]


def test_missing_current_request_gives_no_action():
    table = make_table("alpha", range(1500), cpu_req=float("nan"))
    row = build_recommendations(table).iloc[0]
    assert row["cpu_recommended_request_cores"] == pytest.approx(0.23)
    assert row["cpu_action"] == "none"
    assert "No current CPU request recorded" in row["caveats"]


def test_empty_table_gives_empty_result_with_columns():
    result = build_recommendations(pd.DataFrame(columns=TABLE_COLUMNS))
    assert len(result) == 0
    assert list(result.columns) == COLUMNS