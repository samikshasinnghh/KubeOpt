"""Tests for Phase 13: strategy settings and comparison. Made-up data (synthetic)."""

from dataclasses import replace

import pandas as pd
import pytest

from kubeopt.recommendations import build_recommendations, describe_basis
from kubeopt.recommender import DEFAULT_SETTINGS, RecommenderSettings, recommend_memory_mib
from kubeopt.strategies import COMPARE_COLUMNS, STRATEGIES, compare_strategies
from kubeopt.synthetic import generate_trace

MIB = 1024 * 1024
P99 = replace(DEFAULT_SETTINGS, memory_percentile=0.99)


def outlier_table():
    table = generate_trace("steady", workload="odd", memory_request_mib=128.0)
    table.loc[100, "memory_usage_bytes"] = 1000.0 * MIB
    return table


def test_default_memory_percentile_is_the_highest_sample():
    assert recommend_memory_mib([100 * MIB, 1000 * MIB]) == pytest.approx(1200.0)


def test_p99_memory_ignores_one_outlier():
    values = [100 * MIB] * 1499 + [1000 * MIB]
    assert recommend_memory_mib(values, P99) == pytest.approx(128.0)


def test_coverage_rule_default_lives_in_settings():
    assert DEFAULT_SETTINGS.min_coverage_to_act == 0.50


def test_coverage_rule_from_settings_changes_the_action():
    table = generate_trace("steady", minutes=3600)
    sparse = table[table.index % 5 == 0]
    assert build_recommendations(sparse).iloc[0]["cpu_action"] == "wait"
    relaxed = replace(DEFAULT_SETTINGS, min_coverage_to_act=0.10)
    assert build_recommendations(sparse, relaxed).iloc[0]["cpu_action"] == "decrease"


def test_basis_mentions_the_percentile():
    assert "highest sampled usage" in describe_basis(DEFAULT_SETTINGS)
    assert "p99 of recorded memory usage" in describe_basis(P99)


def test_invalid_settings_are_rejected():
    with pytest.raises(ValueError):
        RecommenderSettings(memory_percentile=0.0)
    with pytest.raises(ValueError):
        RecommenderSettings(memory_percentile=1.5)
    with pytest.raises(ValueError):
        RecommenderSettings(min_coverage_to_act=-0.1)


def test_strategy_names():
    assert list(STRATEGIES) == ["baseline", "memory_p99"]


def test_compare_has_one_row_per_strategy_and_workload():
    table = pd.concat(
        [
            generate_trace("steady", workload="a"),
            generate_trace("steady", workload="b", minutes=100),
        ],
        ignore_index=True,
    )
    result = compare_strategies(table)
    assert list(result.columns) == COMPARE_COLUMNS
    assert list(result["strategy"]) == ["baseline", "baseline", "memory_p99", "memory_p99"]
    assert list(result["workload"]) == ["a", "b", "a", "b"]


def test_compare_shows_p99_memory_below_baseline_for_an_outlier():
    result = compare_strategies(outlier_table()).set_index("strategy")
    baseline = result.loc["baseline", "memory_recommended_request_mib"]
    p99 = result.loc["memory_p99", "memory_recommended_request_mib"]
    assert baseline >= 1200.0
    assert 96.0 <= p99 <= 144.0


def test_baseline_rows_match_the_plain_recommendations():
    table = pd.concat(
        [
            generate_trace("spiky", workload="a"),
            generate_trace("steady", workload="b", minutes=100),
        ],
        ignore_index=True,
    )
    columns = [c for c in COMPARE_COLUMNS if c != "strategy"]
    compared = compare_strategies(table)
    compared = compared[compared["strategy"] == "baseline"][columns].reset_index(drop=True)
    plain = build_recommendations(table)[columns].reset_index(drop=True)
    pd.testing.assert_frame_equal(compared, plain)


def test_compare_without_strategies_is_rejected():
    with pytest.raises(ValueError):
        compare_strategies(generate_trace("steady"), {})