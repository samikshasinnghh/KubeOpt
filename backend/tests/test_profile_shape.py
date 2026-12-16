import math

import numpy as np
import pandas as pd
import pytest

from kubeopt.profile_shape import daily_pattern, shape_measures, two_level_test


def make_table(cpu, request=0.25, workload="web"):
    n = len(cpu)
    return pd.DataFrame(
        {
            "timestamp": [60.0 * (i + 1) for i in range(n)],
            "workload": [workload] * n,
            "container": ["web"] * n,
            "cpu_usage_cores": cpu,
            "cpu_request_cores": [request] * n,
        }
    )


def test_two_level_test_finds_the_jump():
    values = np.array([0.0] * 50 + [1.0] * 50)

    gap, split, low_share = two_level_test(values)

    assert gap == pytest.approx(1.0)
    assert split == pytest.approx(0.5)
    assert low_share == pytest.approx(0.5)


def test_two_level_test_needs_enough_values():
    result = two_level_test(np.linspace(0.0, 1.0, 10))

    assert all(math.isnan(x) for x in result)


def test_two_level_test_on_constant_values_gives_nan():
    result = two_level_test(np.full(50, 0.3))

    assert all(math.isnan(x) for x in result)


def test_two_level_test_ignores_a_jump_at_the_edge():
    values = np.array([0.0] * 95 + [1.0] * 5)

    gap, _, _ = two_level_test(values)

    assert gap == 0.0


def test_daily_pattern_needs_three_full_days():
    group = pd.DataFrame(
        {
            "timestamp": np.arange(1000) * 60.0,
            "cpu_usage_cores": [0.5] * 1000,
        }
    )

    days, strength = daily_pattern(group)

    assert days == 0
    assert math.isnan(strength)


def test_daily_pattern_strength_for_a_work_hours_pattern():
    timestamps = np.arange(5760) * 60.0
    hours = (timestamps // 3600) % 24
    cpu = np.where((hours >= 8) & (hours < 18), 1.0, 0.2)
    group = pd.DataFrame({"timestamp": timestamps, "cpu_usage_cores": cpu})

    days, strength = daily_pattern(group)

    assert days == 3
    assert strength == pytest.approx(0.7395, abs=1e-3)


def test_daily_pattern_is_zero_for_constant_usage():
    group = pd.DataFrame(
        {"timestamp": np.arange(5760) * 60.0, "cpu_usage_cores": [0.5] * 5760}
    )

    days, strength = daily_pattern(group)

    assert days == 3
    assert strength == pytest.approx(0.0)


def test_daily_pattern_needs_enough_points_in_every_hour():
    group = pd.DataFrame(
        {"timestamp": np.arange(192) * 1800.0, "cpu_usage_cores": [0.5] * 192}
    )

    days, strength = daily_pattern(group)

    assert days == 3
    assert math.isnan(strength)


def test_shape_measures_for_a_two_level_workload():
    cpu = [0.0 if i % 5 < 2 else 0.5 for i in range(100)]

    row = shape_measures(make_table(cpu)).iloc[0]

    assert row["cpu_points"] == 100
    assert row["cpu_mean"] == pytest.approx(0.3)
    assert row["cpu_p50"] == pytest.approx(0.5)
    assert row["peak_to_median"] == pytest.approx(1.0)
    assert row["cpu_cv"] == pytest.approx(0.8165, abs=1e-3)
    assert row["idle_share"] == pytest.approx(0.4)
    assert row["two_level_gap"] == pytest.approx(1.0)
    assert row["two_level_split"] == pytest.approx(0.25)
    assert row["low_level_share"] == pytest.approx(0.4)
    assert row["days_covered"] == 0
    assert math.isnan(row["daily_pattern_strength"])


def test_shape_measures_with_no_cpu_values():
    row = shape_measures(make_table([float("nan")] * 5)).iloc[0]

    assert row["cpu_points"] == 0
    assert math.isnan(row["cpu_mean"])
    assert math.isnan(row["two_level_gap"])


def test_zero_request_gives_no_idle_share():
    row = shape_measures(make_table([0.1] * 30, request=0.0)).iloc[0]

    assert math.isnan(row["idle_share"])
    assert row["cpu_mean"] == pytest.approx(0.1)
