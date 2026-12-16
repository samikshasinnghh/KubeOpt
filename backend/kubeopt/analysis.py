"""Basic usage statistics per workload, from stored history."""

import pandas as pd

MIB = 1024 * 1024
PERCENTILES = {"p50": 0.50, "p90": 0.90, "p95": 0.95, "p99": 0.99}
STAT_NAMES = ["avg"] + list(PERCENTILES) + ["max"]
COLUMNS = (
    ["workload", "container", "first_timestamp", "last_timestamp"]
    + ["cpu_points"]
    + ["cpu_" + name for name in STAT_NAMES]
    + ["memory_points"]
    + ["memory_" + name for name in STAT_NAMES]
)


def _describe(series: pd.Series, prefix: str, scale: float = 1.0) -> dict:
    """Statistics over the recorded (non-empty) values of one column."""
    values = series.dropna() / scale
    stats = {prefix + "_points": int(len(values))}
    if values.empty:
        for name in STAT_NAMES:
            stats[prefix + "_" + name] = float("nan")
        return stats
    stats[prefix + "_avg"] = float(values.mean())
    for name, q in PERCENTILES.items():
        stats[prefix + "_" + name] = float(values.quantile(q))
    stats[prefix + "_max"] = float(values.max())
    return stats


def usage_statistics(table: pd.DataFrame) -> pd.DataFrame:
    """One row per workload and container.

    CPU is in cores, memory in MiB. All Pods of a workload are pooled.
    'max' is the highest sampled value, not the true instantaneous peak.
    """
    rows = []
    for (workload, container), group in table.groupby(["workload", "container"]):
        row = {
            "workload": workload,
            "container": container,
            "first_timestamp": float(group["timestamp"].min()),
            "last_timestamp": float(group["timestamp"].max()),
        }
        row.update(_describe(group["cpu_usage_cores"], "cpu"))
        row.update(_describe(group["memory_usage_bytes"], "memory", MIB))
        rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS)
