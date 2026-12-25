"""Tests for the historical replay. All data is made up (synthetic)."""

import math

import pandas as pd
import pytest

from kubeopt.recommendations import build_recommendations
from kubeopt.replay import (
    EVAL_COLUMNS,
    REPLAY_COLUMNS,
    SUMMARY_COLUMNS,
    evaluate_cut,
    split_table,
    summarize_replay,
    walk_forward,
)
from kubeopt.synthetic import generate_trace

MIB = 1024 * 1024
HALF = 2160 * 60.0


def halves(table):
    return split_table(table, HALF)


def test_split_table_partitions_at_the_cut():
    table = generate_trace("steady", minutes=4320)
    history, future = halves(table)
    assert len(history) == 2160 and len(future) == 2160
    assert history["timestamp"].max() < HALF <= future["timestamp"].min()


def test_steady_workload_has_no_shortfall():
    history, future = halves(generate_trace("steady", minutes=4320))
    row = evaluate_cut(history, future).iloc[0]
    assert list(evaluate_cut(history, future).columns) == EVAL_COLUMNS
    assert row["cpu_shortfall_share"] == 0.0
    assert row["memory_shortfall"] == 0.0
    assert row["cpu_change_cores"] == pytest.approx(-0.25)


def test_growing_memory_outruns_the_recommendation():
    table = generate_trace("growing", minutes=4320, memory_request_mib=128.0)
    row = evaluate_cut(*halves(table)).iloc[0]
    assert row["memory_shortfall"] == 1.0
    assert row["memory_future_peak_mib"] > row["memory_recommended_request_mib"]


def test_spiky_cpu_still_exceeds_the_request_in_about_a_tenth_of_minutes():
    row = evaluate_cut(*halves(generate_trace("spiky", minutes=4320))).iloc[0]
    assert row["cpu_shortfall_share"] == pytest.approx(0.1, abs=0.02)


def test_insufficient_history_gives_no_numbers():
    table = generate_trace("steady", minutes=1500)
    row = evaluate_cut(*split_table(table, 300 * 60.0)).iloc[0]
    assert row["status"] == "insufficient"
    assert math.isnan(row["cpu_recommended_request_cores"])
    assert math.isnan(row["cpu_shortfall_share"])
    assert math.isnan(row["memory_shortfall"])


def test_an_outage_in_the_history_is_limited_but_still_evaluated():
    table = generate_trace("steady", minutes=4320, gaps=((600, 1500),))
    row = evaluate_cut(*halves(table)).iloc[0]
    assert row["status"] == "limited"
    assert not math.isnan(row["cpu_recommended_request_cores"])
    assert row["history_points"] == 1260


def test_walk_forward_has_one_row_per_strategy_and_cut():
    result = walk_forward(generate_trace("steady", minutes=4320))
    assert list(result.columns) == REPLAY_COLUMNS
    assert len(result) == 6
    assert list(result["strategy"].unique()) == ["baseline", "memory_p99"]
    assert list(result["cut"].unique()) == [0.5, 0.65, 0.8]


def test_p99_memory_ignores_an_outlier_the_baseline_pays_for():
    table = generate_trace("steady", workload="odd", minutes=4320)
    table.loc[100, "memory_usage_bytes"] = 1000.0 * MIB
    result = walk_forward(table, cut_fractions=(0.5,)).set_index("strategy")
    baseline = result.loc["baseline", "memory_recommended_request_mib"]
    p99 = result.loc["memory_p99", "memory_recommended_request_mib"]
    assert baseline >= 1200.0
    assert p99 <= 200.0
    assert result["memory_shortfall"].eq(0.0).all()


def test_invalid_inputs_are_rejected():
    table = generate_trace("steady", minutes=4320)
    for fractions in ((), (0.0,), (1.0,)):
        with pytest.raises(ValueError):
            walk_forward(table, cut_fractions=fractions)
    with pytest.raises(ValueError):
        walk_forward(table.iloc[0:0])
    with pytest.raises(ValueError):
        walk_forward(table, strategies={})


def test_summary_has_one_row_per_strategy_and_workload():
    summary = summarize_replay(walk_forward(generate_trace("steady", minutes=4320)))
    assert list(summary.columns) == SUMMARY_COLUMNS
    assert list(summary["strategy"]) == ["baseline", "memory_p99"]
    assert summary["cuts"].eq(3).all()
    assert summary["cpu_shortfall_share_mean"].eq(0.0).all()
    assert summarize_replay(pd.DataFrame(columns=REPLAY_COLUMNS)).empty


def test_recommendation_uses_only_the_history():
    table = generate_trace("growing", minutes=4320, memory_request_mib=128.0)
    history, future = halves(table)
    row = evaluate_cut(history, future).iloc[0]
    direct = build_recommendations(history).iloc[0]
    assert row["memory_recommended_request_mib"] == direct["memory_recommended_request_mib"]
    assert row["cpu_recommended_request_cores"] == direct["cpu_recommended_request_cores"]


def test_replay_is_repeatable():
    a = walk_forward(generate_trace("periodic", minutes=4320, seed=5))
    b = walk_forward(generate_trace("periodic", minutes=4320, seed=5))
    pd.testing.assert_frame_equal(a, b)