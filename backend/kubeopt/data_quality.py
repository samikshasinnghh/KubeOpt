"""Data quality checks: is there enough history to trust an analysis?"""

import numpy as np
import pandas as pd

COLUMNS = [
    "workload",
    "container",
    "status",
    "recorded_points",
    "span_hours",
    "coverage",
    "gap_count",
    "longest_gap_minutes",
    "cpu_missing_share",
    "memory_missing_share",
    "request_missing_share",
    "reasons",
]


def data_quality(
    table: pd.DataFrame,
    step_seconds: int = 60,
    min_points: int = 360,
    min_span_hours: float = 24.0,
    min_coverage: float = 0.8,
    max_gap_minutes: float = 60.0,
) -> pd.DataFrame:
    """One row per workload and container, with a verdict and the reasons for it.

    The thresholds are starting choices, not validated standards.
    """
    rows = []
    for (workload, container), group in table.groupby(["workload", "container"]):
        times = np.sort(group["timestamp"].unique())
        points = len(times)
        span_seconds = float(times[-1] - times[0]) if points else 0.0
        expected = int(round(span_seconds / step_seconds)) + 1
        coverage = points / expected if expected else float("nan")
        gaps = np.diff(times)
        gap_count = int((gaps > step_seconds * 1.5).sum())
        longest_gap = float(gaps.max() / 60) if len(gaps) else 0.0
        span_hours = span_seconds / 3600

        insufficient = []
        limited = []
        if points < min_points:
            insufficient.append(
                f"only {points} recorded minutes (need at least {min_points})"
            )
        if span_hours < min_span_hours:
            insufficient.append(
                f"history spans {span_hours:.1f} hours (need at least {min_span_hours:g})"
            )
        if coverage < min_coverage:
            limited.append(
                f"only {coverage:.0%} of the minutes in the span are recorded"
                f" (want at least {min_coverage:.0%})"
            )
        if longest_gap > max_gap_minutes:
            limited.append(
                f"longest gap is {longest_gap:.0f} minutes (want at most {max_gap_minutes:g})"
            )

        if insufficient:
            status = "insufficient"
        elif limited:
            status = "limited"
        else:
            status = "ok"

        rows.append(
            {
                "workload": workload,
                "container": container,
                "status": status,
                "recorded_points": points,
                "span_hours": span_hours,
                "coverage": coverage,
                "gap_count": gap_count,
                "longest_gap_minutes": longest_gap,
                "cpu_missing_share": float(group["cpu_usage_cores"].isna().mean()),
                "memory_missing_share": float(group["memory_usage_bytes"].isna().mean()),
                "request_missing_share": float(
                    group[["cpu_request_cores", "memory_request_bytes"]]
                    .isna()
                    .any(axis=1)
                    .mean()
                ),
                "reasons": "; ".join(insufficient + limited),
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)
