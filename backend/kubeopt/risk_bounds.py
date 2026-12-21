"""Risk bounds (Phase 12): guard rails around the percentile recommendation.

Pure functions only. No database and no data quality gate here.
Every bound can only raise a recommendation, never lower it, and increases
are never capped. The settings are starting choices, not validated standards.
"""

import pandas as pd

from kubeopt.recommender import (
    DEFAULT_SETTINGS,
    NAN,
    RecommenderSettings,
    _round_up,
)

NO_BOUND = "none"
HIGH_CPU_PROFILES = ("spiky", "bimodal")


def _raise_to_highest(unbounded: float, candidates: list) -> tuple[float, str]:
    """Return the larger of the unbounded value and each candidate, with the
    name of the candidate that won, or 'none' if the unbounded value stayed."""
    value = unbounded
    name = NO_BOUND
    for candidate_name, candidate in candidates:
        if candidate > value:
            value = candidate
            name = candidate_name
    return value, name


def bound_cpu(
    unbounded: float,
    current: float,
    highest: float,
    cpu_profile: str,
    settings: RecommenderSettings = DEFAULT_SETTINGS,
) -> tuple[float, str]:
    """Apply the CPU bounds. Returns (cores, bound name).

    peak_floor: a share of the highest sample, for spiky, bimodal and variable.
    max_decrease: the request may not drop below a share of the current request.
    A missing input skips the bound that needs it.
    """
    if pd.isna(unbounded):
        return NAN, NO_BOUND
    candidates = []
    if pd.notna(highest):
        share = None
        if cpu_profile in HIGH_CPU_PROFILES:
            share = settings.cpu_peak_floor_spiky
        elif cpu_profile == "variable":
            share = settings.cpu_peak_floor_variable
        if share is not None:
            candidates.append(
                ("peak_floor", _round_up(highest * share, settings.cpu_step_cores))
            )
    if pd.notna(current) and current > 0:
        floor = current * (1 - settings.max_cpu_decrease)
        candidates.append(("max_decrease", _round_up(floor, settings.cpu_step_cores)))
    return _raise_to_highest(unbounded, candidates)


def bound_memory(
    unbounded: float,
    current: float,
    highest_mib: float,
    memory_profile: str,
    settings: RecommenderSettings = DEFAULT_SETTINGS,
) -> tuple[float, str]:
    """Apply the memory bounds. Returns (MiB, bound name).

    varying_headroom: for varying memory, the highest sample times the larger
    headroom, floored and rounded up like the normal recommendation.
    max_decrease: the request may not drop below a share of the current request.
    A missing input skips the bound that needs it.
    """
    if pd.isna(unbounded):
        return NAN, NO_BOUND
    candidates = []
    if memory_profile == "varying" and pd.notna(highest_mib):
        raw = highest_mib * settings.memory_headroom_varying
        candidates.append(
            (
                "varying_headroom",
                _round_up(max(raw, settings.memory_floor_mib), settings.memory_step_mib),
            )
        )
    if pd.notna(current) and current > 0:
        floor = current * (1 - settings.max_memory_decrease)
        candidates.append(
            ("max_decrease", _round_up(floor, settings.memory_step_mib))
        )
    return _raise_to_highest(unbounded, candidates)