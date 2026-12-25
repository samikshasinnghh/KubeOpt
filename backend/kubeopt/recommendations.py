"""Recommendations: the percentile calculation behind the data quality gate."""

import pandas as pd

from kubeopt.data_quality import data_quality
from kubeopt.profile_classify import profile_workloads
from kubeopt.recommender import (
    DEFAULT_SETTINGS,
    MIB,
    NAN,
    RecommenderSettings,
    action_for,
    recommend_cpu_cores,
    recommend_memory_mib,
    relative_change,
)
from kubeopt.request_comparison import request_comparison
from kubeopt.risk_bounds import NO_BOUND, bound_cpu, bound_memory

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
    "cpu_bound",
    "memory_bound",
    "cpu_unbounded_cores",
    "memory_unbounded_mib",
]

MIN_COVERAGE_TO_ACT = DEFAULT_SETTINGS.min_coverage_to_act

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
BOUND_CAVEAT = (
    "Risk bound applied to {resource} ({rule}): the unbounded value was {value}."
)


def _memory_basis(settings: RecommenderSettings) -> str:
    if settings.memory_percentile >= 1:
        return "highest sampled usage"
    return f"p{settings.memory_percentile * 100:g} of recorded memory usage"


def describe_basis(settings: RecommenderSettings) -> str:
    return (
        f"CPU: p{settings.cpu_percentile * 100:g} of recorded usage x "
        f"{settings.cpu_headroom:g}, floor {settings.cpu_floor_cores:g} cores, "
        f"rounded up to {settings.cpu_step_cores:g}. "
        f"Memory: {_memory_basis(settings)} x {settings.memory_headroom:g}, "
        f"floor {settings.memory_floor_mib:g} MiB, "
        f"rounded up to {settings.memory_step_mib:g} MiB. "
        "Samples from all Pods of a workload are pooled. "
        f"Risk bounds only raise a number: a request may not drop by more than "
        f"{settings.max_cpu_decrease:.0%} (CPU) or {settings.max_memory_decrease:.0%} "
        f"(memory) in one step; spiky and bimodal CPU keep at least "
        f"{settings.cpu_peak_floor_spiky:.0%} of the highest sample, variable CPU "
        f"{settings.cpu_peak_floor_variable:.0%}; varying memory uses headroom "
        f"{settings.memory_headroom_varying:g}."
    )


def _highest(values) -> float:
    """Highest recorded value, or NaN if nothing is recorded."""
    recorded = pd.Series(values, dtype="float64").dropna()
    return float(recorded.max()) if not recorded.empty else NAN


def build_recommendations(
    table: pd.DataFrame,
    settings: RecommenderSettings = DEFAULT_SETTINGS,
    min_coverage_to_act: float | None = None,
) -> pd.DataFrame:
    """One row per workload and container, gated by the data quality verdict.

    Risk bounds (CPU and memory) raise the percentile numbers where the
    workload's shape or a large drop makes the plain number risky. They never
    lower a number. The actions are computed from the bounded numbers.

    A 'limited' row with coverage below min_coverage_to_act gets 'wait' for
    every action that would otherwise be given. Any other 'limited' row never
    advises lowering memory: that action becomes 'wait' too, because a gap in
    the history may hide the peak.
    """
    if min_coverage_to_act is None:
        min_coverage_to_act = settings.min_coverage_to_act
    quality = data_quality(table)
    current = request_comparison(table)[
        ["workload", "container", "cpu_request_cores", "memory_request_mib"]
    ]
    merged = quality.merge(current, on=["workload", "container"], how="left")
    groups = {key: group for key, group in table.groupby(["workload", "container"])}
    basis = describe_basis(settings)

    profiles = {}
    if not table.empty:
        for profile in profile_workloads(table).to_dict("records"):
            profiles[(profile["workload"], profile["container"])] = profile

    rows = []
    for record in merged.to_dict("records"):
        key = (record["workload"], record["container"])
        group = groups[key]
        profile = profiles.get(key, {})
        cpu_profile = profile.get("cpu_profile", "unknown")
        memory_profile = profile.get("memory_profile", "unknown")
        status = record["status"]
        coverage = record["coverage"]
        cpu_current = record["cpu_request_cores"]
        memory_current = record["memory_request_mib"]
        caveats = [BASE_CAVEAT]

        cpu_bound = NO_BOUND
        memory_bound = NO_BOUND
        if status == "insufficient":
            cpu_rec = NAN
            memory_rec = NAN
            cpu_unbounded = NAN
            memory_unbounded = NAN
            caveats.append("No recommendation: not enough history.")
        else:
            cpu_unbounded = recommend_cpu_cores(group["cpu_usage_cores"], settings)
            memory_unbounded = recommend_memory_mib(
                group["memory_usage_bytes"], settings
            )
            cpu_rec, cpu_bound = bound_cpu(
                cpu_unbounded,
                cpu_current,
                _highest(group["cpu_usage_cores"]),
                cpu_profile,
                settings,
            )
            memory_rec, memory_bound = bound_memory(
                memory_unbounded,
                memory_current,
                _highest(group["memory_usage_bytes"]) / MIB,
                memory_profile,
                settings,
            )
            if status == "limited":
                caveats.append(
                    "Low confidence: the history has gaps or low coverage (see reasons)."
                )
            if cpu_bound != NO_BOUND:
                caveats.append(
                    BOUND_CAVEAT.format(
                        resource="CPU",
                        rule=cpu_bound,
                        value=f"{cpu_unbounded:.2f} cores",
                    )
                )
            if memory_bound != NO_BOUND:
                caveats.append(
                    BOUND_CAVEAT.format(
                        resource="memory",
                        rule=memory_bound,
                        value=f"{memory_unbounded:g} MiB",
                    )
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
                "cpu_bound": cpu_bound,
                "memory_bound": memory_bound,
                "cpu_unbounded_cores": cpu_unbounded,
                "memory_unbounded_mib": memory_unbounded,
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)