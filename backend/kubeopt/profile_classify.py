"""Classify each workload's CPU and memory shape, with a confidence that
depends on how good the stored history is."""

import pandas as pd

from kubeopt.data_quality import data_quality
from kubeopt.profile_shape import shape_measures

NAN = float("nan")
IDLE_SHARE = 0.9
TWO_LEVEL_GAP = 0.2
TWO_LEVEL_MIN_LOW_SHARE = 0.15
SPIKY_LOW_SHARE = 0.75
VARIABLE_CV = 0.5
VARIABLE_PEAK_TO_MEDIAN = 3.0
MEMORY_FLAT_SPREAD = 0.05

CONFIDENCE = {"ok": "normal", "limited": "low", "insufficient": "very low"}
BLIND_SPOT = "bursts shorter than about 2 minutes cannot be seen in this data"
TWO_LEVEL_CAVEAT = "the median and average fall between the two levels and describe neither"
SPIKY_CAVEAT = (
    "real peaks are probably higher than the sampled values, because each point "
    "is a 2 minute average; a batch job that is busy a small share of the time "
    "looks the same in this data"
)

COLUMNS = [
    "workload",
    "container",
    "cpu_profile",
    "memory_profile",
    "confidence",
    "data_status",
    "why",
    "caveats",
    "data_notes",
]


def classify_cpu(row) -> tuple[str, str]:
    """Return (label, reason). The first matching rule wins."""
    if row["cpu_points"] == 0:
        return "unknown", "no CPU values recorded"

    idle = row["idle_share"]
    if pd.notna(idle) and idle >= IDLE_SHARE:
        return (
            "idle",
            f"CPU is below 5% of the request in {idle:.0%} of recorded minutes",
        )

    gap, low = row["two_level_gap"], row["low_level_share"]
    if pd.notna(gap) and gap >= TWO_LEVEL_GAP and low >= TWO_LEVEL_MIN_LOW_SHARE:
        split = row["two_level_split"]
        if low >= SPIKY_LOW_SHARE:
            return (
                "spiky",
                f"CPU is mostly low, with rare high moments: {1 - low:.0%} of "
                f"minutes are above {split:.2f} cores "
                f"(the jump is {gap:.0%} of the full range)",
            )
        return (
            "bimodal",
            f"CPU sits at two levels: {low:.0%} of minutes are below "
            f"{split:.2f} cores and the rest are above it "
            f"(the jump is {gap:.0%} of the full range)",
        )

    cv, ratio = row["cpu_cv"], row["peak_to_median"]
    if (pd.notna(cv) and cv >= VARIABLE_CV) or (
        pd.notna(ratio) and ratio >= VARIABLE_PEAK_TO_MEDIAN
    ):
        return (
            "variable",
            f"CPU swings widely (variability {cv:.2f}, p99 is {ratio:.1f} times the median)",
        )

    return (
        "steady",
        f"CPU varies little (variability {cv:.2f}, p99 is {ratio:.2f} times the median)",
    )


def classify_memory(spread: float) -> tuple[str, str]:
    """Label memory by the spread of its middle 90 percent of values.

    One odd reading cannot change the label. Steady growth, such as a leak,
    would widen the spread. Growth over time is not tested separately yet.
    """
    if pd.isna(spread):
        return "unknown", "no memory values recorded"
    text = f"the middle 90% of memory values spans {spread:.1%} of the median"
    if spread < MEMORY_FLAT_SPREAD:
        return "flat", text
    return "varying", text


def _memory_spread(table: pd.DataFrame) -> dict:
    result = {}
    for key, group in table.groupby(["workload", "container"]):
        memory = group["memory_usage_bytes"].dropna()
        median = memory.median() if len(memory) else 0.0
        if len(memory) and median > 0:
            result[key] = float((memory.quantile(0.95) - memory.quantile(0.05)) / median)
        else:
            result[key] = NAN
    return result


def profile_workloads(table: pd.DataFrame) -> pd.DataFrame:
    """One row per workload and container, with label, reason and confidence."""
    shape = shape_measures(table).set_index(["workload", "container"])
    quality = data_quality(table).set_index(["workload", "container"])
    memory_spread = _memory_spread(table)

    rows = []
    for key, measures in shape.iterrows():
        workload, container = key
        cpu_profile, cpu_why = classify_cpu(measures)
        memory_profile, memory_why = classify_memory(memory_spread[key])
        status = quality.loc[key, "status"]

        caveats = []
        if cpu_profile == "steady":
            caveats.append(BLIND_SPOT)
        if cpu_profile == "bimodal":
            caveats.append(TWO_LEVEL_CAVEAT)
        if cpu_profile == "spiky":
            caveats.append(SPIKY_CAVEAT)

        rows.append(
            {
                "workload": workload,
                "container": container,
                "cpu_profile": cpu_profile,
                "memory_profile": memory_profile,
                "confidence": CONFIDENCE[status],
                "data_status": status,
                "why": cpu_why + "; " + memory_why,
                "caveats": "; ".join(caveats),
                "data_notes": quality.loc[key, "reasons"],
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)
