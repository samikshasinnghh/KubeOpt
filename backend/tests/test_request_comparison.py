import math

import pandas as pd
import pytest

from kubeopt.request_comparison import MIB, request_comparison


def make_table(
    cpu_usage,
    memory_usage,
    cpu_request=0.2,
    cpu_limit=1.0,
    memory_request=20.0 * MIB,
    memory_limit=40.0 * MIB,
):
    n = len(cpu_usage)
    return pd.DataFrame(
        {
            "timestamp": [60.0 * (i + 1) for i in range(n)],
            "workload": ["web"] * n,
            "container": ["web"] * n,
            "cpu_usage_cores": cpu_usage,
            "memory_usage_bytes": memory_usage,
            "cpu_request_cores": cpu_request,
            "cpu_limit_cores": cpu_limit,
            "memory_request_bytes": memory_request,
            "memory_limit_bytes": memory_limit,
        }
    )


def test_cpu_ratios_against_request_and_limit():
    table = make_table([0.1, 0.2, 0.3, 0.4], [10.0 * MIB] * 4)

    row = request_comparison(table).iloc[0]

    assert row["cpu_request_cores"] == pytest.approx(0.2)
    assert row["cpu_limit_cores"] == pytest.approx(1.0)
    assert row["cpu_vs_request_p50"] == pytest.approx(1.25)
    assert row["cpu_vs_request_p95"] == pytest.approx(1.925)
    assert row["cpu_vs_request_max"] == pytest.approx(2.0)
    assert row["cpu_share_above_request"] == pytest.approx(0.5)
    assert row["cpu_vs_limit_max"] == pytest.approx(0.4)


def test_memory_ratios_and_sizes_in_mib():
    table = make_table([0.1] * 4, [10.0 * MIB] * 4)

    row = request_comparison(table).iloc[0]

    assert row["memory_request_mib"] == pytest.approx(20.0)
    assert row["memory_limit_mib"] == pytest.approx(40.0)
    assert row["memory_vs_request_p50"] == pytest.approx(0.5)
    assert row["memory_share_above_request"] == pytest.approx(0.0)
    assert row["memory_vs_limit_max"] == pytest.approx(0.25)


def test_missing_limit_gives_nan_but_keeps_request_ratios():
    table = make_table(
        [0.1] * 4,
        [10.0 * MIB] * 4,
        cpu_limit=float("nan"),
        memory_limit=float("nan"),
    )

    row = request_comparison(table).iloc[0]

    assert math.isnan(row["cpu_limit_cores"])
    assert math.isnan(row["cpu_vs_limit_max"])
    assert math.isnan(row["memory_limit_mib"])
    assert math.isnan(row["memory_vs_limit_max"])
    assert not math.isnan(row["cpu_vs_request_p50"])


def test_zero_request_is_treated_as_missing():
    table = make_table([0.1] * 4, [10.0 * MIB] * 4, cpu_request=0.0)

    row = request_comparison(table).iloc[0]

    assert math.isnan(row["cpu_vs_request_p50"])
    assert math.isnan(row["cpu_vs_request_max"])
    assert math.isnan(row["cpu_share_above_request"])
    assert not math.isnan(row["memory_vs_request_p50"])


def test_request_in_effect_at_each_minute_is_used():
    table = make_table(
        [0.2] * 4,
        [10.0 * MIB] * 4,
        cpu_request=[0.2, 0.2, 0.4, 0.4],
    )

    row = request_comparison(table).iloc[0]

    assert row["cpu_vs_request_max"] == pytest.approx(1.0)
    assert row["cpu_share_above_request"] == pytest.approx(0.0)
    assert row["cpu_request_cores"] == pytest.approx(0.4)
