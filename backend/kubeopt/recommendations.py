"""Recommendations: the percentile calculation behind the data quality gate."""

import pandas as pd

from kubeopt.data_quality import data_quality
from kubeopt.recommender import (
    DEFAULT_SETTINGS,
    NAN,
    RecommenderSettings,
    action_for,
    recommend_cpu_cores,
    recommend_memory_mib,
    relative_change,
)
from kubeopt.request_comparison import request_comparison

COLUMNS = [
    "workload",
    "container",
    "status",
    "reasons",
    "cpu_current_request_cores",
    "cpu_recommended_request_cores",
    "cpu_change_pct",
    "cpu_action",
    "memory_current_request_mib",
    "memory_recommended_request_mib",
    "memory_change_pct",
    "memory_action",
    "basis",
    "caveats",
]

MIN_COVERAGE_TO_ACT = 0.50

BASE_CAVEAT = (
    "Samples are one minute apart, so short bursts are not seen and the highest "
    "sample is not the true peak. Requests only: limits are not recommended."
)
WAIT_CAVEAT = (
    "Memory decrease not advised yet: the history has gaps, so the peak may have "
    "been missed. Collect more continuous data first."
)
LOW_COVERAGE_CAVEAT = (
    "No action advised yet: only {coverage:.0%} of the minutes in the history are "
    "recorded, below the {minimum:.0%} needed to act on a change. The numbers are "
    "shown for information. Collect more continuous data first."
)


def describe_basis(settings: RecommenderSettings) -> str:
    return (
        f"CPU: p{settings.cpu_percentile * 100:g} of recorded usage x "
        f"{settings.cpu_headroom:g}, floor {settings.cpu_floor_cores:g} cores, "
        f"rounded up to {settings.cpu_step_cores:g}. "
        f"Memory: highest sampled usage x {settings.memory_headroom:g}, "
        f"floor {settings.memory_floor_mib:g} MiB, "
        f"rounded up to {settings.memory_step_mib:g} MiB. "
        "Samples from all Pods of a workload are pooled."
    )


def build_recommendations(
    table: pd.DataFrame,
    settings: RecommenderSettings = DEFAULT_SETTINGS,
    min_coverage_to_act: float = MIN_COVERAGE_TO_ACT,
) -> pd.DataFrame:
    """One row per workload and container, gated by the data quality verdict.

    A 'limited' row with coverage below min_coverage_to_act gets 'wait' for
    every action that would otherwise be given. Any other 'limited' row never
    advises lowering memory: that action becomes 'wait' too, because a gap in
    the history may hide the peak.
    """
    quality = data_quality(table)
    current = request_comparison(table)[
        ["workload", "container", "cpu_request_cores", "memory_request_mib"]
    ]
    merged = quality.merge(current, on=["workload", "container"], how="left")
    groups = {key: group for key, group in table.groupby(["workload", "container"])}
    basis = describe_basis(settings)

    rows = []
    for record in merged.to_dict("records"):
        group = groups[(record["workload"], record["container"])]
        status = record["status"]
        coverage = record["coverage"]
        cpu_current = record["cpu_request_cores"]
        memory_current = record["memory_request_mib"]
        caveats = [BASE_CAVEAT]

        if status == "insufficient":
            cpu_rec = NAN
            memory_rec = NAN
            caveats.append("No recommendation: not enough history.")
        else:
            cpu_rec = recommend_cpu_cores(group["cpu_usage_cores"], settings)
            memory_rec = recommend_memory_mib(group["memory_usage_bytes"], settings)
            if status == "limited":
                caveats.append(
                    "Low confidence: the history has gaps or low coverage (see reasons)."
                )
            if pd.isna(cpu_rec):
                caveats.append("No CPU usage recorded.")
            if pd.isna(memory_rec):
                caveats.append("No memory usage recorded.")
            if pd.isna(cpu_current):
                caveats.append("No current CPU request recorded.")
            if pd.isna(memory_current):
                caveats.append("No current memory request recorded.")

        cpu_action = action_for(cpu_current, cpu_rec, settings)
        memory_action = action_for(memory_current, memory_rec, settings)

        if status == "limited" and coverage < min_coverage_to_act:
            if cpu_action != "none":
                cpu_action = "wait"
            if memory_action != "none":
                memory_action = "wait"
            caveats.append(
                LOW_COVERAGE_CAVEAT.format(
                    coverage=coverage, minimum=min_coverage_to_act
                )
            )
        if status == "limited" and memory_action == "decrease":
            memory_action = "wait"
            caveats.append(WAIT_CAVEAT)

        rows.append(
            {
                "workload": record["workload"],
                "container": record["container"],
                "status": status,
                "reasons": record["reasons"],
                "cpu_current_request_cores": cpu_current,
                "cpu_recommended_request_cores": cpu_rec,
                "cpu_change_pct": relative_change(cpu_current, cpu_rec) * 100,
                "cpu_action": cpu_action,
                "memory_current_request_mib": memory_current,
                "memory_recommended_request_mib": memory_rec,
                "memory_change_pct": relative_change(memory_current, memory_rec) * 100,
                "memory_action": memory_action,
                "basis": basis,
                "caveats": " ".join(caveats),
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)
