import pandas as pd
import pytest

from kubeopt.data_quality import data_quality


def make_table(times, workload="web"):
    n = len(times)
    return pd.DataFrame(
        {
            "timestamp": [float(t) for t in times],
            "workload": [workload] * n,
            "container": ["web"] * n,
            "cpu_usage_cores": [0.1] * n,
            "memory_usage_bytes": [1000.0] * n,
            "cpu_request_cores": [0.25] * n,
            "memory_request_bytes": [4096.0] * n,
        }
    )


def minutes(count):
    return [i * 60 for i in range(count)]


def test_long_dense_history_is_ok():
    row = data_quality(make_table(minutes(1500))).iloc[0]

    assert row["status"] == "ok"
    assert row["reasons"] == ""
    assert row["recorded_points"] == 1500
    assert row["coverage"] == pytest.approx(1.0)
    assert row["gap_count"] == 0


def test_short_history_is_insufficient():
    row = data_quality(make_table(minutes(100))).iloc[0]

    assert row["status"] == "insufficient"
    assert "100 recorded minutes" in row["reasons"]
    assert "history spans" in row["reasons"]


def test_a_long_gap_makes_it_limited():
    times = [i * 60 for i in range(1500) if not 700 <= i < 800]

    row = data_quality(make_table(times)).iloc[0]

    assert row["status"] == "limited"
    assert row["gap_count"] == 1
    assert row["longest_gap_minutes"] == pytest.approx(101.0)
    assert "longest gap is 101 minutes" in row["reasons"]


def test_sparse_sampling_makes_it_limited():
    times = [i * 180 for i in range(500)]

    row = data_quality(make_table(times)).iloc[0]

    assert row["status"] == "limited"
    assert row["coverage"] < 0.8
    assert "of the minutes in the span are recorded" in row["reasons"]


def test_missing_shares_are_counted():
    table = make_table(minutes(1500))
    table.loc[:149, "cpu_usage_cores"] = float("nan")
    table.loc[:14, "memory_request_bytes"] = float("nan")

    row = data_quality(table).iloc[0]

    assert row["cpu_missing_share"] == pytest.approx(0.1)
    assert row["memory_missing_share"] == pytest.approx(0.0)
    assert row["request_missing_share"] == pytest.approx(0.01)


def test_one_row_per_workload():
    both = pd.concat(
        [make_table(minutes(1500), "a"), make_table(minutes(100), "b")],
        ignore_index=True,
    )

    report = data_quality(both).set_index("workload")

    assert report.loc["a", "status"] == "ok"
    assert report.loc["b", "status"] == "insufficient"
