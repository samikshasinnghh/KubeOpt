"""Print recommendations for stored metrics. Read-only: nothing is changed.

Run from the repo root:
    python -m kubeopt.recommend --namespace workloads
"""

import argparse
import sys
import time

import pandas as pd

from kubeopt.db.session import get_sessionmaker
from kubeopt.recommendations import build_recommendations
from kubeopt.storage import load_samples

SHORT_NAMES = {
    "workload": "workload",
    "container": "container",
    "status": "status",
    "cpu_current_request_cores": "cpu_now",
    "cpu_recommended_request_cores": "cpu_rec",
    "cpu_action": "cpu_act",
    "memory_current_request_mib": "mem_now",
    "memory_recommended_request_mib": "mem_rec",
    "memory_action": "mem_act",
}


def _bounds_line(record: dict) -> str | None:
    """One line about the risk bounds, or None if the row has no numbers."""
    if pd.isna(record["cpu_unbounded_cores"]) and pd.isna(record["memory_unbounded_mib"]):
        return None
    parts = []
    if record["cpu_bound"] != "none":
        parts.append(
            f"cpu {record['cpu_bound']} (unbounded {record['cpu_unbounded_cores']:.2f} cores)"
        )
    if record["memory_bound"] != "none":
        parts.append(
            f"memory {record['memory_bound']} (unbounded {record['memory_unbounded_mib']:g} MiB)"
        )
    return "; ".join(parts) if parts else "none applied"


def format_report(result: pd.DataFrame, detail: bool = False) -> str:
    """Plain-text report. CPU is in cores, memory in MiB."""
    if result.empty:
        return "No stored data found for this cluster and namespace."
    compact = result[list(SHORT_NAMES)].rename(columns=SHORT_NAMES)
    lines = [
        compact.to_string(
            index=False, float_format=lambda v: f"{v:.3f}", na_rep="-"
        )
    ]
    if detail:
        for record in result.to_dict("records"):
            lines.append("")
            lines.append(f"{record['workload']} / {record['container']}: {record['status']}")
            if record["reasons"]:
                lines.append(f"  reasons: {record['reasons']}")
            bounds = _bounds_line(record)
            if bounds is not None:
                lines.append(f"  bounds: {bounds}")
            lines.append(f"  caveats: {record['caveats']}")
        lines.append("")
        lines.append(f"Basis: {result['basis'].iloc[0]}")
    lines.append("")
    lines.append("Recommendations only. Nothing is changed in the cluster.")
    return "\n".join(lines)


def run(
    cluster: str, namespace: str, hours: float | None, workload: str | None
) -> pd.DataFrame:
    """Load stored samples (all history unless hours is given) and build the table."""
    end = time.time()
    start = 0.0 if hours is None else end - hours * 3600
    with get_sessionmaker()() as session:
        table = load_samples(session, cluster, namespace, start, end, workload)
    return build_recommendations(table)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Show request recommendations.")
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--cluster", default="kind-kubeopt")
    parser.add_argument("--hours", type=float, default=None)
    parser.add_argument("--workload", default=None)
    parser.add_argument("--detail", action="store_true")
    args = parser.parse_args(argv)

    result = run(args.cluster, args.namespace, args.hours, args.workload)
    print(format_report(result, args.detail))
    return 0


if __name__ == "__main__":
    sys.exit(main())