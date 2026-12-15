"""Collects usage, requests and limits into one table."""

import pandas as pd

from kubeopt import queries
from kubeopt.prometheus_client import PrometheusClient, Sample

KEYS = ["timestamp", "namespace", "pod", "container"]

COLUMN_NAMES = {
    "cpu_usage": "cpu_usage_cores",
    "memory_usage": "memory_usage_bytes",
    "cpu_request": "cpu_request_cores",
    "cpu_limit": "cpu_limit_cores",
    "memory_request": "memory_request_bytes",
    "memory_limit": "memory_limit_bytes",
}


def workload_name(pod: str) -> str:
    """Deployment Pod names end in two generated parts; strip them (v1 shortcut)."""
    parts = pod.rsplit("-", 2)
    return parts[0] if len(parts) == 3 else pod


def align_window(start: float, end: float, step_seconds: int) -> tuple[int, int]:
    """Round both ends down to a multiple of the step, so every run asks for
    the same timestamps and repeated saves line up."""
    aligned_start = (int(start) // step_seconds) * step_seconds
    aligned_end = (int(end) // step_seconds) * step_seconds
    return aligned_start, aligned_end


def _to_frame(samples: list[Sample], column: str) -> pd.DataFrame:
    rows = [
        {
            "timestamp": s.timestamp,
            "namespace": s.labels.get("namespace"),
            "pod": s.labels.get("pod"),
            "container": s.labels.get("container"),
            column: s.value,
        }
        for s in samples
    ]
    frame = pd.DataFrame(rows, columns=KEYS + [column])
    frame["timestamp"] = frame["timestamp"].astype("float64")
    frame[column] = frame[column].astype("float64")
    return frame


def collect(
    client: PrometheusClient,
    namespace: str,
    start: float,
    end: float,
    step_seconds: int = 60,
) -> pd.DataFrame:
    start, end = align_window(start, end, step_seconds)
    frames = {}
    for name, query in queries.all_queries(namespace).items():
        samples = client.query_range(query, start, end, step_seconds)
        frames[name] = _to_frame(samples, name)

    table = frames["cpu_usage"].merge(frames["memory_usage"], on=KEYS, how="outer")
    for name in ("cpu_request", "cpu_limit", "memory_request", "memory_limit"):
        table = table.merge(frames[name], on=KEYS, how="left")

    table = table.rename(columns=COLUMN_NAMES)
    table.insert(4, "workload", table["pod"].map(workload_name))
    return table.sort_values(["workload", "timestamp"]).reset_index(drop=True)
