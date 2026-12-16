import math

import pandas as pd
import pytest

from kubeopt.analysis import COLUMNS, MIB, usage_statistics


def make_table(cpu, memory_bytes, workload="web", container="web"):
    n = len(cpu)
    return pd.DataFrame(
        {
            "timestamp": [60.0 * (i + 1) for i in range(n)],
            "workload": [workload] * n,
            "container": [container] * n,
            "cpu_usage_cores": cpu,
            "memory_usage_bytes": memory_bytes,
        }
    )


def test_percentiles_of_one_to_one_hundred():
    cpu = [float(i) for i in range(1, 101)]
    table = make_table(cpu, [float(MIB)] * 100)

    row = usage_statistics(table).iloc[0]

    assert row["cpu_points"] == 100
    assert row["cpu_avg"] == pytest.approx(50.5)
    assert row["cpu_p50"] == pytest.approx(50.5)
    assert row["cpu_p90"] == pytest.approx(90.1)
    assert row["cpu_p95"] == pytest.approx(95.05)
    assert row["cpu_p99"] == pytest.approx(99.01)
    assert row["cpu_max"] == 100.0


def test_memory_is_reported_in_mib():
    table = make_table([0.1] * 3, [2.0 * MIB] * 3)

    row = usage_statistics(table).iloc[0]

    assert row["memory_avg"] == pytest.approx(2.0)
    assert row["memory_max"] == pytest.approx(2.0)


def test_empty_values_are_skipped():
    table = make_table([1.0, float("nan"), 3.0], [float(MIB), float(MIB), float("nan")])

    row = usage_statistics(table).iloc[0]

    assert row["cpu_points"] == 2
    assert row["cpu_avg"] == pytest.approx(2.0)
    assert row["memory_points"] == 2


def test_all_empty_gives_nan_and_zero_points():
    table = make_table([float("nan"), float("nan")], [float(MIB), float(MIB)])

    row = usage_statistics(table).iloc[0]

    assert row["cpu_points"] == 0
    assert math.isnan(row["cpu_avg"])
    assert math.isnan(row["cpu_max"])


def test_one_row_per_workload_and_container():
    a = make_table([1.0, 2.0], [float(MIB)] * 2, workload="a")
    b = make_table([3.0, 4.0], [float(MIB)] * 2, workload="b")

    result = usage_statistics(pd.concat([a, b], ignore_index=True))

    assert list(result["workload"]) == ["a", "b"]
    assert list(result.columns) == COLUMNS
    assert result["cpu_avg"].tolist() == pytest.approx([1.5, 3.5])
