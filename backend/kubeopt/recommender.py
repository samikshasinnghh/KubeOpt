"""Percentile recommender: the core calculation for CPU and memory requests.

Pure functions only. No database and no data quality gate here.
The settings are starting choices, not validated standards.
"""

import math
from dataclasses import dataclass

import pandas as pd

MIB = 1024 * 1024
NAN = float("nan")


@dataclass(frozen=True)
class RecommenderSettings:
    cpu_percentile: float = 0.90
    cpu_headroom: float = 1.15
    cpu_floor_cores: float = 0.01
    cpu_step_cores: float = 0.01
    memory_headroom: float = 1.20
    memory_floor_mib: float = 32.0
    memory_step_mib: float = 16.0
    keep_band: float = 0.10
    # Risk bounds (Phase 12). Each one can only raise a recommendation.
    # Largest allowed drop below the current request, as a fraction of it.
    max_cpu_decrease: float = 0.50
    max_memory_decrease: float = 0.30
    # CPU floor as a share of the highest sample, by CPU profile.
    cpu_peak_floor_spiky: float = 0.80  # used for spiky and bimodal
    cpu_peak_floor_variable: float = 0.60
    # Memory headroom used instead of memory_headroom when memory is "varying".
    memory_headroom_varying: float = 1.30
    # Phase 13 strategy options.
    # Share of memory samples used as the peak: 1.0 is the highest sample,
    # 0.99 ignores one odd reading in a hundred.
    memory_percentile: float = 1.0
    # A history with low coverage needs this share of recorded minutes before
    # any action is advised.
    min_coverage_to_act: float = 0.50

    def __post_init__(self):
        if not 0 < self.memory_percentile <= 1:
            raise ValueError("memory_percentile must be above 0 and at most 1")
        if not 0 <= self.min_coverage_to_act <= 1:
            raise ValueError("min_coverage_to_act must be between 0 and 1")


DEFAULT_SETTINGS = RecommenderSettings()


def _recorded(values) -> pd.Series:
    """The recorded (non-empty) values as floats."""
    return pd.Series(values, dtype="float64").dropna()


def _round_up(value: float, step: float) -> float:
    """Round up to the next multiple of step. The inner round avoids float noise."""
    return round(math.ceil(round(value / step, 9)) * step, 6)


def recommend_cpu_cores(values, settings: RecommenderSettings = DEFAULT_SETTINGS) -> float:
    """CPU request in cores: percentile of usage, times headroom, floored, rounded up."""
    recorded = _recorded(values)
    if recorded.empty:
        return NAN
    raw = float(recorded.quantile(settings.cpu_percentile)) * settings.cpu_headroom
    return _round_up(max(raw, settings.cpu_floor_cores), settings.cpu_step_cores)


def recommend_memory_mib(
    values_bytes, settings: RecommenderSettings = DEFAULT_SETTINGS
) -> float:
    """Memory request in MiB: highest sampled usage, times headroom, floored, rounded up.

    The highest sample is not the true peak, because samples are one minute apart.
    With memory_percentile below 1 the percentile replaces the highest sample.
    """
    recorded = _recorded(values_bytes)
    if recorded.empty:
        return NAN
    raw = float(recorded.quantile(settings.memory_percentile)) / MIB * settings.memory_headroom
    return _round_up(max(raw, settings.memory_floor_mib), settings.memory_step_mib)


def relative_change(current: float, recommended: float) -> float:
    """(recommended - current) / current as a fraction, or NaN if either is unusable."""
    if pd.isna(current) or pd.isna(recommended) or current <= 0:
        return NAN
    return (recommended - current) / current


def action_for(
    current: float, recommended: float, settings: RecommenderSettings = DEFAULT_SETTINGS
) -> str:
    """'increase', 'decrease', 'keep' (within the keep band) or 'none' (no usable numbers)."""
    change = relative_change(current, recommended)
    if pd.isna(change):
        return "none"
    if abs(change) <= settings.keep_band:
        return "keep"
    return "increase" if change > 0 else "decrease"
