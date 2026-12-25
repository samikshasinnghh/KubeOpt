"""Historical replay (Phase 15): would a recommendation have held up?

Pure functions only. A table is cut in two at a time. The recommender sees only
the history before the cut. The recommended numbers (not the actions, which are
"wait" on thin data) are then checked against the future after the cut.
The measures and cut points are starting choices, not validated standards.
"""

import pandas as pd

from kubeopt.recommendations import build_recommendations
from kubeopt.recommender import DEFAULT_SETTINGS, MIB, NAN, RecommenderSettings
from kubeopt.strategies import STRATEGIES

DEFAULT_CUT_FRACTIONS = (0.5, 0.65, 0.8)

EVAL_COLUMNS = [
    "workload",
    "container",
    "status",
    "history_points",
    "future_points",
    "cpu_current_request_cores",
    "cpu_recommended_request_cores",
    "cpu_change_cores",
    "cpu_future_peak_cores",
    "cpu_shortfall_share",
    "memory_current_request_mib",
    "memory_recommended_request_mib",
    "memory_change_mib",
    "memory_future_peak_mib",
    "memory_shortfall",
]
REPLAY_COLUMNS = ["strategy", "cut"] + EVAL_COLUMNS
SUMMARY_COLUMNS = [
    "strategy",
    "workload",
    "container",
    "cuts",
    "cpu_shortfall_share_mean",
    "cpu_shortfall_share_max",
    "memory_shortfall_rate",
    "cpu_change_cores_mean",
    "memory_change_mib_mean",
]


def split_table(table: pd.DataFrame, cut_timestamp: float):
    """(history, future): rows before the cut, and rows at or after it."""
    history = table[table["timestamp"] < cut_timestamp].reset_index(drop=True)
    future = table[table["timestamp"] >= cut_timestamp].reset_index(drop=True)
    return history, future


def evaluate_cut(
    history: pd.DataFrame,
    future: pd.DataFrame,
    settings: RecommenderSettings = DEFAULT_SETTINGS,
) -> pd.DataFrame:
    """One row per workload and container in the history.

    cpu_shortfall_share: share of recorded future minutes with CPU above the
    recommended request. memory_shortfall: 1.0 if the future memory peak went
    above the recommended request (an out-of-memory risk), else 0.0.
    Both are NaN when there is no recommended number or no future data.
    The change columns are recommended minus current (negative = smaller request).
    """
    recommendations = build_recommendations(history, settings)
    future_groups = {key: g for key, g in future.groupby(["workload", "container"])}
    history_points = {
        key: int(g["timestamp"].nunique())
        for key, g in history.groupby(["workload", "container"])
    }
    rows = []
    for rec in recommendations.to_dict("records"):
        key = (rec["workload"], rec["container"])
        group = future_groups.get(key)
        cpu_rec = rec["cpu_recommended_request_cores"]
        mem_rec = rec["memory_recommended_request_mib"]
        cpu_now = rec["cpu_current_request_cores"]
        mem_now = rec["memory_current_request_mib"]
        if group is None:
            cpu_future = pd.Series(dtype="float64")
            mem_future = pd.Series(dtype="float64")
        else:
            cpu_future = group["cpu_usage_cores"].dropna()
            mem_future = group["memory_usage_bytes"].dropna() / MIB
        cpu_peak = float(cpu_future.max()) if len(cpu_future) else NAN
        mem_peak = float(mem_future.max()) if len(mem_future) else NAN
        share = NAN
        if pd.notna(cpu_rec) and len(cpu_future):
            share = float((cpu_future > cpu_rec).mean())
        mem_short = NAN
        if pd.notna(mem_rec) and pd.notna(mem_peak):
            mem_short = float(mem_peak > mem_rec)
        rows.append(
            {
                "workload": rec["workload"],
                "container": rec["container"],
                "status": rec["status"],
                "history_points": history_points.get(key, 0),
                "future_points": 0 if group is None else int(group["timestamp"].nunique()),
                "cpu_current_request_cores": cpu_now,
                "cpu_recommended_request_cores": cpu_rec,
                "cpu_change_cores": cpu_rec - cpu_now if pd.notna(cpu_rec) and pd.notna(cpu_now) else NAN,
                "cpu_future_peak_cores": cpu_peak,
                "cpu_shortfall_share": share,
                "memory_current_request_mib": mem_now,
                "memory_recommended_request_mib": mem_rec,
                "memory_change_mib": mem_rec - mem_now if pd.notna(mem_rec) and pd.notna(mem_now) else NAN,
                "memory_future_peak_mib": mem_peak,
                "memory_shortfall": mem_short,
            }
        )
    return pd.DataFrame(rows, columns=EVAL_COLUMNS)


def walk_forward(
    table: pd.DataFrame,
    strategies: dict | None = None,
    cut_fractions: tuple = DEFAULT_CUT_FRACTIONS,
) -> pd.DataFrame:
    """Replay every strategy at several cut points (shares of the time span).

    Several cuts keep one lucky or unlucky cut from deciding the result.
    """
    if table.empty:
        raise ValueError("the table is empty")
    if not cut_fractions or any(not 0 < f < 1 for f in cut_fractions):
        raise ValueError("cut_fractions must be a non-empty set of values between 0 and 1")
    strategies = STRATEGIES if strategies is None else strategies
    if not strategies:
        raise ValueError("at least one strategy is needed")
    start = float(table["timestamp"].min())
    end = float(table["timestamp"].max())
    frames = []
    for name, settings in strategies.items():
        for fraction in cut_fractions:
            history, future = split_table(table, start + fraction * (end - start))
            frame = evaluate_cut(history, future, settings)
            if frame.empty:
                continue
            frame.insert(0, "cut", fraction)
            frame.insert(0, "strategy", name)
            frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=REPLAY_COLUMNS)
    return pd.concat(frames, ignore_index=True)[REPLAY_COLUMNS]


def summarize_replay(result: pd.DataFrame) -> pd.DataFrame:
    """One row per strategy, workload and container, averaged over the cuts."""
    if result.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    grouped = result.groupby(["strategy", "workload", "container"], sort=False)
    summary = grouped.agg(
        cuts=("cut", "count"),
        cpu_shortfall_share_mean=("cpu_shortfall_share", "mean"),
        cpu_shortfall_share_max=("cpu_shortfall_share", "max"),
        memory_shortfall_rate=("memory_shortfall", "mean"),
        cpu_change_cores_mean=("cpu_change_cores", "mean"),
        memory_change_mib_mean=("memory_change_mib", "mean"),
    ).reset_index()
    return summary[SUMMARY_COLUMNS]