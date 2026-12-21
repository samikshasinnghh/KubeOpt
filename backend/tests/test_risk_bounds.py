"""Tests for the risk bounds. All numbers are small made-up values (synthetic)."""

import math

import pytest

from kubeopt.risk_bounds import bound_cpu, bound_memory

NAN = float("nan")


def test_steady_cpu_has_no_bound():
    value, name = bound_cpu(0.10, 0.10, 0.20, "steady")
    assert value == pytest.approx(0.10)
    assert name == "none"


def test_spiky_cpu_peak_floor():
    value, name = bound_cpu(0.10, 0.12, 0.50, "spiky")
    assert value == pytest.approx(0.40)
    assert name == "peak_floor"


def test_bimodal_cpu_peak_floor():
    value, name = bound_cpu(0.20, 0.30, 1.0, "bimodal")
    assert value == pytest.approx(0.80)
    assert name == "peak_floor"


def test_variable_cpu_peak_floor():
    value, name = bound_cpu(0.20, 0.30, 1.0, "variable")
    assert value == pytest.approx(0.60)
    assert name == "peak_floor"


def test_cpu_max_decrease():
    value, name = bound_cpu(0.10, 1.0, 0.20, "steady")
    assert value == pytest.approx(0.50)
    assert name == "max_decrease"


def test_memory_max_decrease():
    value, name = bound_memory(64.0, 200.0, 50.0, "flat")
    assert value == pytest.approx(144.0)
    assert name == "max_decrease"


def test_memory_varying_headroom():
    value, name = bound_memory(64.0, 64.0, 50.0, "varying")
    assert value == pytest.approx(80.0)
    assert name == "varying_headroom"


def test_memory_flat_has_no_headroom_bound():
    value, name = bound_memory(64.0, 64.0, 50.0, "flat")
    assert value == pytest.approx(64.0)
    assert name == "none"


def test_cpu_missing_unbounded_gives_nan():
    value, name = bound_cpu(NAN, 1.0, 1.0, "spiky")
    assert math.isnan(value)
    assert name == "none"


def test_memory_missing_unbounded_gives_nan():
    value, name = bound_memory(NAN, 100.0, 50.0, "varying")
    assert math.isnan(value)
    assert name == "none"


def test_cpu_missing_current_skips_max_decrease():
    value, name = bound_cpu(0.10, NAN, 0.50, "spiky")
    assert value == pytest.approx(0.40)
    assert name == "peak_floor"
    value, name = bound_cpu(0.10, NAN, 0.50, "steady")
    assert value == pytest.approx(0.10)
    assert name == "none"


def test_memory_missing_current_skips_max_decrease():
    value, name = bound_memory(64.0, NAN, 50.0, "varying")
    assert value == pytest.approx(80.0)
    assert name == "varying_headroom"
    value, name = bound_memory(64.0, NAN, 50.0, "flat")
    assert value == pytest.approx(64.0)
    assert name == "none"


def test_cpu_missing_highest_skips_peak_floor():
    value, name = bound_cpu(0.10, 0.12, NAN, "spiky")
    assert value == pytest.approx(0.10)
    assert name == "none"


def test_memory_missing_highest_skips_varying_headroom():
    value, name = bound_memory(64.0, 64.0, NAN, "varying")
    assert value == pytest.approx(64.0)
    assert name == "none"


def test_cpu_larger_bound_is_named():
    value, name = bound_cpu(0.10, 2.0, 1.0, "spiky")
    assert value == pytest.approx(1.0)
    assert name == "max_decrease"


def test_cpu_unbounded_above_all_floors_stays():
    value, name = bound_cpu(0.90, 1.0, 1.0, "spiky")
    assert value == pytest.approx(0.90)
    assert name == "none"


def test_memory_larger_bound_is_named():
    value, name = bound_memory(64.0, 400.0, 50.0, "varying")
    assert value == pytest.approx(288.0)
    assert name == "max_decrease"


@pytest.mark.parametrize(
    "profile", ["steady", "idle", "unknown", "spiky", "bimodal", "variable"]
)
def test_cpu_bound_never_lowers_the_value(profile):
    value, _ = bound_cpu(0.30, 0.20, 0.25, profile)
    assert value >= 0.30


@pytest.mark.parametrize("profile", ["flat", "varying", "unknown"])
def test_memory_bound_never_lowers_the_value(profile):
    value, _ = bound_memory(128.0, 100.0, 60.0, profile)
    assert value >= 128.0