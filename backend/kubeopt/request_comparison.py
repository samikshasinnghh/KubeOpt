"""Compare stored usage with requests and limits."""

import pandas as pd

MIB = 1024 * 1024
NAN = float("nan")

COLUMNS = [
    "workload",
    "container",
    "cpu_request_cores",
    "cpu_limit_cores",
    "cpu_vs_request_p50",
    "cpu_vs_request_p95",
    "cpu_vs_request_max",
    "cpu_share_above_request",
    "cpu_vs_limit_max",
    "memory_request_mib",
    "memory_limit_mib",
    "memory_vs_request_p50",
    "memory_vs_request_p95",
    "memory_vs_request_max",
    "memory_share_above_request",
    "memory_vs_limit_max",
]


def _latest(series: pd.Series) -> float:
    """The most recent recorded value, or NaN if there is none."""
    values = series.dropna()
    return float(values.iloc[-1]) if len(values) else NAN


def _ratio(usage: pd.Series, reference: pd.Series) -> pd.Series:
    """Usage divided by the request or limit in effect at the same minute.

    Missing or zero references give no ratio, so those minutes are skipped.
    """
    reference = reference.where(reference > 0)
    return (usage / reference).dropna()


def _quantile(values: pd.Series, q: float) -> float:
    return float(values.quantile(q)) if len(values) else NAN


def _max(values: pd.Series) -> float:
    return float(values.max()) if len(values) else NAN


def _share_above(ratio: pd.Series) -> float:
    return float((ratio > 1).mean()) if len(ratio) else NAN


def request_comparison(table: pd.DataFrame) -> pd.DataFrame:
    """One row per workload and container. Ratios are fractions (1.0 = 100%)."""
    rows = []
    for (workload, container), group in table.groupby(["workload", "container"]):
        group = group.sort_values("timestamp")
        cpu_req = _ratio(group["cpu_usage_cores"], group["cpu_request_cores"])
        cpu_lim = _ratio(group["cpu_usage_cores"], group["cpu_limit_cores"])
        mem_req = _ratio(group["memory_usage_bytes"], group["memory_request_bytes"])
        mem_lim = _ratio(group["memory_usage_bytes"], group["memory_limit_bytes"])
        rows.append(
            {
                "workload": workload,
                "container": container,
                "cpu_request_cores": _latest(group["cpu_request_cores"]),
                "cpu_limit_cores": _latest(group["cpu_limit_cores"]),
                "cpu_vs_request_p50": _quantile(cpu_req, 0.50),
                "cpu_vs_request_p95": _quantile(cpu_req, 0.95),
                "cpu_vs_request_max": _max(cpu_req),
                "cpu_share_above_request": _share_above(cpu_req),
                "cpu_vs_limit_max": _max(cpu_lim),
                "memory_request_mib": _latest(group["memory_request_bytes"]) / MIB,
                "memory_limit_mib": _latest(group["memory_limit_bytes"]) / MIB,
                "memory_vs_request_p50": _quantile(mem_req, 0.50),
                "memory_vs_request_p95": _quantile(mem_req, 0.95),
                "memory_vs_request_max": _max(mem_req),
                "memory_share_above_request": _share_above(mem_req),
                "memory_vs_limit_max": _max(mem_lim),
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)
