import math

import numpy as np
import pandas as pd
import pytest

from kubeopt.profile_classify import (
    classify_cpu,
    classify_memory,
    profile_workloads,
)


def row(**changes):
    base = {
        "cpu_points": 100,
        "idle_share": 0.0,
        "two_level_gap": 0.02,
        "two_level_split": 0.1,
        "low_level_share": 0.5,
        "cpu_cv": 0.1,
        "peak_to_median": 1.2,
    }
    base.update(changes)
    return base


def test_idle_workload():
    label, why = classify_cpu(row(idle_share=0.95))

    assert label == "idle"
    assert "95%" in why


def test_idle_threshold_is_inclusive():
    assert classify_cpu(row(idle_share=0.9))[0] == "idle"


def test_idle_wins_over_two_levels():
    label, _ = classify_cpu(
        row(idle_share=0.95, two_level_gap=0.5, low_level_share=0.4)
    )

    assert label == "idle"


def test_balanced_two_levels_is_bimodal():
    label, why = classify_cpu(
        row(two_level_gap=0.3, two_level_split=0.07, low_level_share=0.4)
    )

    assert label == "bimodal"
    assert "40%" in why


def test_rare_high_moments_is_spiky():
    label, why = classify_cpu(
        row(two_level_gap=0.9, two_level_split=0.5, low_level_share=0.9)
    )

    assert label == "spiky"
    assert "10%" in why


@pytest.mark.parametrize("low_share, expected", [(0.75, "spiky"), (0.74, "bimodal")])
def test_spiky_threshold(low_share, expected):
    label, _ = classify_cpu(row(two_level_gap=0.3, low_level_share=low_share))

    assert label == expected


def test_wide_variability_is_variable():
    assert classify_cpu(row(cpu_cv=0.6))[0] == "variable"


def test_big_peak_to_median_is_variable():
    assert classify_cpu(row(peak_to_median=3.5))[0] == "variable"


def test_calm_workload_is_steady():
    label, why = classify_cpu(row())

    assert label == "steady"
    assert "0.10" in why


def test_no_cpu_values_is_unknown():
    assert classify_cpu(row(cpu_points=0))[0] == "unknown"


def test_missing_two_level_test_falls_through_to_steady():
    label, _ = classify_cpu(
        row(two_level_gap=float("nan"), low_level_share=float("nan"))
    )

    assert label == "steady"


@pytest.mark.parametrize(
    "spread, expected",
    [(0.0, "flat"), (0.049, "flat"), (0.05, "varying"), (0.6, "varying")],
)
def test_memory_labels(spread, expected):
    assert classify_memory(spread)[0] == expected


def test_memory_without_values_is_unknown():
    assert classify_memory(float("nan"))[0] == "unknown"


def make_table(workload, cpu, memory):
    n = len(cpu)
    return pd.DataFrame(
        {
            "timestamp": [60.0 * (i + 1) for i in range(n)],
            "workload": [workload] * n,
            "container": ["app"] * n,
            "cpu_usage_cores": cpu,
            "memory_usage_bytes": memory,
            "cpu_request_cores": [0.25] * n,
            "memory_request_bytes": [2e8] * n,
        }
    )


def test_dense_steady_workload_gets_normal_confidence():
    table = make_table("web", [0.1] * 1500, [1e8] * 1500)

    result = profile_workloads(table).iloc[0]

    assert result["cpu_profile"] == "steady"
    assert result["memory_profile"] == "flat"
    assert result["data_status"] == "ok"
    assert result["confidence"] == "normal"
    assert "2 minutes" in result["caveats"]


def test_short_history_gets_very_low_confidence():
    table = make_table("web", [0.1] * 100, [1e8] * 100)

    result = profile_workloads(table).iloc[0]

    assert result["data_status"] == "insufficient"
    assert result["confidence"] == "very low"
    assert "recorded minutes" in result["data_notes"]


def test_spiky_and_bimodal_workloads_get_their_caveats():
    spiky = make_table(
        "spiky", [1.0 if i % 10 == 0 else 0.02 for i in range(600)], [1e8] * 600
    )
    bimodal = make_table(
        "bimodal", [0.0 if i % 5 < 2 else 0.5 for i in range(600)], [1e8] * 600
    )

    result = profile_workloads(pd.concat([spiky, bimodal], ignore_index=True))
    by_name = result.set_index("workload")

    assert list(result["workload"]) == ["bimodal", "spiky"]
    assert by_name.loc["spiky", "cpu_profile"] == "spiky"
    assert "peaks" in by_name.loc["spiky", "caveats"]
    assert by_name.loc["bimodal", "cpu_profile"] == "bimodal"
    assert "describe neither" in by_name.loc["bimodal", "caveats"]


def test_one_odd_memory_reading_does_not_change_the_label():
    table = make_table("web", [0.1] * 100, [0.0] + [1e8] * 99)

    result = profile_workloads(table).iloc[0]

    assert result["memory_profile"] == "flat"


def test_growing_memory_is_varying():
    memory = np.linspace(1e8, 2e8, 100).tolist()
    table = make_table("web", [0.1] * 100, memory)

    result = profile_workloads(table).iloc[0]

    assert result["memory_profile"] == "varying"
