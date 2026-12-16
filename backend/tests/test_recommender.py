import math

import pandas as pd
import pytest

from kubeopt.recommender import (
    MIB,
    action_for,
    recommend_cpu_cores,
    recommend_memory_mib,
    relative_change,
)


def test_cpu_uses_p90_with_headroom_and_rounds_up():
    values = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    # p90 = 0.91, times 1.15 = 1.0465, rounded up to 1.05
    assert recommend_cpu_cores(values) == pytest.approx(1.05)


def test_cpu_respects_floor():
    assert recommend_cpu_cores([0.0001] * 5) == pytest.approx(0.01)


def test_cpu_ignores_missing_values():
    # p90 = 0.5, times 1.15 = 0.575, rounded up to 0.58
    assert recommend_cpu_cores([0.5, float("nan"), 0.5]) == pytest.approx(0.58)


def test_cpu_no_data_gives_nan():
    assert math.isnan(recommend_cpu_cores([]))
    assert math.isnan(recommend_cpu_cores([float("nan"), float("nan")]))


def test_memory_uses_max_with_headroom():
    values = pd.Series([100 * MIB, 200 * MIB, 150 * MIB])
    # max 200 MiB, times 1.2 = 240 MiB, already a multiple of 16
    assert recommend_memory_mib(values) == pytest.approx(240.0)


def test_memory_rounds_up_to_step():
    # 100 MiB times 1.2 = 120 MiB, rounded up to 128 MiB
    assert recommend_memory_mib([100 * MIB]) == pytest.approx(128.0)


def test_memory_respects_floor():
    assert recommend_memory_mib([1 * MIB]) == pytest.approx(32.0)


def test_memory_no_data_gives_nan():
    assert math.isnan(recommend_memory_mib([]))
    assert math.isnan(recommend_memory_mib([float("nan")]))


def test_relative_change():
    assert relative_change(0.5, 0.25) == pytest.approx(-0.5)
    assert relative_change(1.0, 1.5) == pytest.approx(0.5)


def test_relative_change_without_usable_current():
    assert math.isnan(relative_change(0.0, 1.0))
    assert math.isnan(relative_change(float("nan"), 1.0))
    assert math.isnan(relative_change(1.0, float("nan")))


def test_action_for_changes():
    assert action_for(1.0, 1.05) == "keep"
    assert action_for(1.0, 0.95) == "keep"
    assert action_for(1.0, 1.2) == "increase"
    assert action_for(1.0, 0.8) == "decrease"


def test_action_for_missing_gives_none():
    assert action_for(float("nan"), 1.0) == "none"
    assert action_for(1.0, float("nan")) == "none"
    assert action_for(0.0, 1.0) == "none"
