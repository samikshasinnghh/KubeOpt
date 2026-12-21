"""Risk bounds inside the recommendations table. Made-up data (synthetic)."""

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


def make_table(workload, minutes, cpu_fn, mem_fn, cpu_req=0.5, mem_req_mib=256):
    rows = [
        {
            "timestamp": float(m * 60),
            "namespace": "workloads",
            "pod": workload + "-pod",
            "container": "app",
            "workload": workload,
            "cpu_usage_cores": cpu_fn(m),
            "memory_usage_bytes": float(mem_fn(m) * MIB),
            "cpu_request_cores": cpu_req,
            "cpu_limit_cores": 1.0,
            "memory_request_bytes": float(mem_req_mib * MIB),
            "memory_limit_bytes": float(512 * MIB),
        }
        for m in minutes
    ]
    return pd.DataFrame(rows, columns=TABLE_COLUMNS)


def flat_cpu(m):
    return 0.2


def flat_memory(m):
    return 100


def test_spiky_cpu_is_raised_to_the_peak_floor():
    # 10% of minutes at 1.0 core, the rest at 0.05: classified spiky.
    table = make_table(
        "spiky", range(1500), lambda m: 1.0 if m % 10 == 0 else 0.05, flat_memory
    )
    row = build_recommendations(table).iloc[0]
    assert row["status"] == "ok"
    # Unbounded p90 x 1.15 is about 0.17; the floor is 80% of 1.0 = 0.8.
    assert row["cpu_unbounded_cores"] == pytest.approx(0.17)
    assert row["cpu_bound"] == "peak_floor"
    assert row["cpu_recommended_request_cores"] == pytest.approx(0.8)
    assert row["cpu_action"] == "increase"
    assert "peak_floor" in row["caveats"]


def test_varying_memory_gets_more_headroom():
    # Memory alternates between 50 and 100 MiB: classified varying.
    table = make_table(
        "varying",
        range(1500),
        flat_cpu,
        lambda m: 50 if m % 2 else 100,
        mem_req_mib=128,
    )
    row = build_recommendations(table).iloc[0]
    # Unbounded: 100 x 1.2 = 120 -> 128. Varying: 100 x 1.3 = 130 -> 144.
    assert row["memory_unbounded_mib"] == pytest.approx(128.0)
    assert row["memory_bound"] == "varying_headroom"
    assert row["memory_recommended_request_mib"] == pytest.approx(144.0)
    assert row["memory_action"] == "increase"


def test_steady_row_is_only_limited_by_max_decrease():
    row = build_recommendations(
        make_table("steady", range(1500), flat_cpu, flat_memory)
    ).iloc[0]
    assert row["cpu_unbounded_cores"] == pytest.approx(0.23)
    assert row["cpu_bound"] == "max_decrease"
    assert row["memory_unbounded_mib"] == pytest.approx(128.0)
    assert row["memory_bound"] == "max_decrease"
    assert "Risk bound applied to CPU" in row["caveats"]


def test_insufficient_row_has_no_bounds():
    row = build_recommendations(
        make_table("short", range(100), flat_cpu, flat_memory)
    ).iloc[0]
    assert row["cpu_bound"] == "none"
    assert row["memory_bound"] == "none"
    assert math.isnan(row["cpu_unbounded_cores"])
    assert math.isnan(row["memory_unbounded_mib"])


def test_bound_columns_are_in_the_table():
    for name in ["cpu_bound", "memory_bound", "cpu_unbounded_cores", "memory_unbounded_mib"]:
        assert name in COLUMNS
    assert len(COLUMNS) == 18