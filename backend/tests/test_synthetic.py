"""Tests for the synthetic trace generator. All data is made up (synthetic)."""

import numpy as np
import pytest

from kubeopt.recommendations import build_recommendations
from kubeopt.synthetic import KINDS, SYNTHETIC_NAMESPACE, TABLE_COLUMNS, generate_trace

MIB = 1024 * 1024


def test_columns_and_namespace_mark_the_data_as_synthetic():
    table = generate_trace("steady")
    assert list(table.columns) == TABLE_COLUMNS
    assert set(table["namespace"]) == {SYNTHETIC_NAMESPACE}
    assert len(table) == 1500


def test_same_seed_gives_same_trace():
    a = generate_trace("spiky", seed=3)
    b = generate_trace("spiky", seed=3)
    assert a.equals(b)


def test_different_seed_gives_different_trace():
    a = generate_trace("steady", seed=1)
    b = generate_trace("steady", seed=2)
    assert not a["cpu_usage_cores"].equals(b["cpu_usage_cores"])


def test_steady_stays_near_its_level():
    table = generate_trace("steady")
    assert table["cpu_usage_cores"].between(0.15, 0.25).all()
    assert table["memory_usage_bytes"].between(95 * MIB, 105 * MIB).all()


def test_spiky_has_a_spike_every_tenth_minute():
    table = generate_trace("spiky")
    assert int((table["cpu_usage_cores"] > 0.5).sum()) == 150


def test_periodic_follows_a_daily_wave():
    table = generate_trace("periodic", minutes=3000)
    cpu = table["cpu_usage_cores"].to_numpy()
    assert cpu[360] > cpu[1080] + 0.2
    assert cpu[360] == pytest.approx(cpu[1800], abs=0.05)


def test_growing_memory_rises():
    table = generate_trace("growing")
    memory = table["memory_usage_bytes"].to_numpy()
    assert memory[-1] > memory[0] * 2


def test_gaps_remove_minutes():
    table = generate_trace("steady", minutes=500, gaps=((100, 200),))
    assert len(table) == 400
    assert not table["timestamp"].between(6000, 11999).any()


def test_unknown_kind_is_rejected():
    with pytest.raises(ValueError):
        generate_trace("random")


@pytest.mark.parametrize("kind", KINDS)
def test_values_are_never_negative(kind):
    table = generate_trace(kind)
    assert (table["cpu_usage_cores"] >= 0).all()
    assert (table["memory_usage_bytes"] >= 0).all()
    assert not np.isnan(table["cpu_usage_cores"]).any()


def test_spiky_trace_triggers_the_peak_floor():
    row = build_recommendations(generate_trace("spiky")).iloc[0]
    assert row["status"] == "ok"
    assert row["cpu_bound"] == "peak_floor"
    assert row["cpu_recommended_request_cores"] >= 0.7