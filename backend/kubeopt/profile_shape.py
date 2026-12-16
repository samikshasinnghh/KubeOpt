"""Shape measures for each workload's CPU history."""

import numpy as np
import pandas as pd

NAN = float("nan")
IDLE_SHARE_OF_REQUEST = 0.05
MIN_SIDE_POINTS = 10
MIN_DAYS_FOR_DAILY_PATTERN = 3
MIN_POINTS_PER_HOUR = 10

COLUMNS = [
    "workload",
    "container",
    "cpu_points",
    "cpu_mean",
    "cpu_p50",
    "cpu_p99",
    "cpu_cv",
    "peak_to_median",
    "idle_share",
    "two_level_gap",
    "two_level_split",
    "low_level_share",
    "days_covered",
    "daily_pattern_strength",
]


def two_level_test(values: np.ndarray) -> tuple[float, float, float]:
    """Look for one big jump between neighbouring sorted values.

    Returns (gap, split_value, low_share): the jump as a share of the full
    range, the middle of the jump, and the share of values below it. Both
    sides must hold at least MIN_SIDE_POINTS values. Returns NaNs otherwise.
    A simple home-made test, not a standard statistical one.
    """
    ordered = np.sort(values)
    span = ordered[-1] - ordered[0] if len(ordered) else 0.0
    if len(ordered) < 2 * MIN_SIDE_POINTS or span <= 0:
        return NAN, NAN, NAN
    jumps = np.diff(ordered)
    lo = MIN_SIDE_POINTS - 1
    hi = len(jumps) - MIN_SIDE_POINTS + 1
    window = jumps[lo:hi]
    if len(window) == 0:
        return NAN, NAN, NAN
    best = int(np.argmax(window)) + lo
    split = float((ordered[best] + ordered[best + 1]) / 2)
    low_share = float((best + 1) / len(ordered))
    return float(jumps[best] / span), split, low_share


def daily_pattern(group: pd.DataFrame) -> tuple[int, float]:
    """Return (full days of history, strength of the hour-of-day pattern).

    Strength is the spread of the 24 hourly average CPU values divided by the
    overall average. It is NaN unless the history spans at least
    MIN_DAYS_FOR_DAILY_PATTERN full 24 hour periods and every hour of the day
    has at least MIN_POINTS_PER_HOUR recorded points, because a daily rhythm
    cannot be shown from less.
    """
    times = group["timestamp"]
    full_days = int((times.max() - times.min()) // 86400)
    if full_days < MIN_DAYS_FOR_DAILY_PATTERN:
        return full_days, NAN
    cpu = group["cpu_usage_cores"].dropna()
    if cpu.empty or cpu.mean() <= 0:
        return full_days, NAN
    hours = pd.to_datetime(group.loc[cpu.index, "timestamp"], unit="s", utc=True).dt.hour
    counts = hours.value_counts()
    if len(counts) < 24 or counts.min() < MIN_POINTS_PER_HOUR:
        return full_days, NAN
    hourly = cpu.groupby(hours).mean()
    return full_days, float(hourly.std(ddof=0) / cpu.mean())


def shape_measures(table: pd.DataFrame) -> pd.DataFrame:
    """One row per workload and container."""
    rows = []
    for (workload, container), group in table.groupby(["workload", "container"]):
        group = group.sort_values("timestamp")
        cpu = group["cpu_usage_cores"].dropna()
        request = group["cpu_request_cores"].dropna()
        row = {"workload": workload, "container": container, "cpu_points": len(cpu)}
        if cpu.empty:
            row.update({c: NAN for c in COLUMNS[3:]})
            rows.append(row)
            continue

        mean = float(cpu.mean())
        p50 = float(cpu.quantile(0.5))
        p99 = float(cpu.quantile(0.99))
        gap, split, low_share = two_level_test(cpu.to_numpy())
        days, strength = daily_pattern(group)

        if len(request) and request.iloc[-1] > 0:
            idle = float((cpu < IDLE_SHARE_OF_REQUEST * request.iloc[-1]).mean())
        else:
            idle = NAN

        row.update(
            {
                "cpu_mean": mean,
                "cpu_p50": p50,
                "cpu_p99": p99,
                "cpu_cv": float(cpu.std(ddof=0) / mean) if mean > 0 else NAN,
                "peak_to_median": p99 / p50 if p50 > 0 else NAN,
                "idle_share": idle,
                "two_level_gap": gap,
                "two_level_split": split,
                "low_level_share": low_share,
                "days_covered": days,
                "daily_pattern_strength": strength,
            }
        )
        rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS)
