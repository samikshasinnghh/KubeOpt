"""Strategy comparison (Phase 13): the same data under different settings.

Pure functions only. A strategy is a name and a RecommenderSettings.
The settings are starting choices, not validated standards.
"""

from dataclasses import replace

import pandas as pd

from kubeopt.recommendations import build_recommendations
from kubeopt.recommender import DEFAULT_SETTINGS

STRATEGIES = {
    "baseline": DEFAULT_SETTINGS,
    "memory_p99": replace(DEFAULT_SETTINGS, memory_percentile=0.99),
}

COMPARE_COLUMNS = [
    "strategy",
    "workload",
    "container",
    "status",
    "cpu_recommended_request_cores",
    "cpu_bound",
    "cpu_action",
    "memory_recommended_request_mib",
    "memory_bound",
    "memory_action",
]


def compare_strategies(table: pd.DataFrame, strategies: dict | None = None) -> pd.DataFrame:
    """One row per strategy, workload and container, in strategy order."""
    strategies = STRATEGIES if strategies is None else strategies
    if not strategies:
        raise ValueError("at least one strategy is needed")
    frames = []
    for name, settings in strategies.items():
        result = build_recommendations(table, settings)
        result.insert(0, "strategy", name)
        frames.append(result[COMPARE_COLUMNS])
    return pd.concat(frames, ignore_index=True)