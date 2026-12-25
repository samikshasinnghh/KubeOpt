"""Synthetic traces for backtesting. Every row is made up (synthetic).

Pure functions only. Nothing here touches the database, and the namespace is
always "synthetic", so these rows can never be mistaken for measured data.
The shapes and numbers are starting choices, not validated.
"""

import numpy as np
import pandas as pd

SYNTHETIC_NAMESPACE = "synthetic"
KINDS = ("steady", "spiky", "periodic", "growing")
MIB = 1024 * 1024
NOISE = 0.03
DAY_MINUTES = 1440

TABLE_COLUMNS = [
    "timestamp",
    "namespace",
    "pod",
    "container",
    "workload",
    "cpu_usage_cores",
    "memory_usage_bytes",
    "cpu_request_cores",
    "cpu_limit_cores",
    "memory_request_bytes",
    "memory_limit_bytes",
]


def generate_trace(
    kind: str,
    workload: str | None = None,
    minutes: int = 1500,
    seed: int = 0,
    cpu_request_cores: float = 0.5,
    memory_request_mib: float = 256.0,
    step_seconds: int = 60,
    start_timestamp: float = 0.0,
    gaps: tuple = (),
) -> pd.DataFrame:
    """One workload, one container, one sample per step, in the collector's table shape.

    steady: flat CPU 0.2 cores, flat memory 100 MiB.
    spiky: CPU 0.05 cores, but 1.0 core every 10th minute; flat memory.
    periodic: CPU follows a daily sine wave around 0.2 cores; flat memory.
    growing: flat CPU, memory rising from 50 to 150 MiB (a leak).
    gaps: (first_minute, end_minute) ranges that are removed, like an outage.
    The same seed gives the same trace.
    """
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; choose from {KINDS}")
    if minutes < 2:
        raise ValueError("minutes must be at least 2")
    rng = np.random.default_rng(seed)
    m = np.arange(minutes)
    memory_mib = np.full(minutes, 100.0)
    if kind == "steady":
        cpu = np.full(minutes, 0.2)
    elif kind == "spiky":
        cpu = np.where(m % 10 == 0, 1.0, 0.05)
    elif kind == "periodic":
        cpu = 0.2 + 0.15 * np.sin(2 * np.pi * m / DAY_MINUTES)
    else:
        cpu = np.full(minutes, 0.2)
        memory_mib = 50.0 + 100.0 * m / (minutes - 1)
    cpu = np.clip(cpu * (1 + rng.normal(0, NOISE, minutes)), 0.0, None)
    memory_mib = np.clip(memory_mib * (1 + rng.normal(0, NOISE / 3, minutes)), 0.0, None)

    keep = np.ones(minutes, dtype=bool)
    for first, end in gaps:
        keep &= ~((m >= first) & (m < end))

    name = workload or f"synthetic-{kind}"
    table = pd.DataFrame(
        {
            "timestamp": start_timestamp + m * float(step_seconds),
            "namespace": SYNTHETIC_NAMESPACE,
            "pod": name + "-pod",
            "container": "app",
            "workload": name,
            "cpu_usage_cores": cpu,
            "memory_usage_bytes": memory_mib * MIB,
            "cpu_request_cores": float(cpu_request_cores),
            "cpu_limit_cores": 1.0,
            "memory_request_bytes": float(memory_request_mib * MIB),
            "memory_limit_bytes": float(512 * MIB),
        },
        columns=TABLE_COLUMNS,
    )
    return table[keep].reset_index(drop=True)