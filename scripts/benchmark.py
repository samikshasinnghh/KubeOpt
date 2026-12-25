"""Reproducible benchmark on SYNTHETIC traces only. No database or cluster needed."""

from pathlib import Path

import pandas as pd

from kubeopt.replay import summarize_replay, walk_forward
from kubeopt.synthetic import KINDS, generate_trace

SEEDS = range(5)
MINUTES = 4320
# name: (current CPU request in cores, current memory request in MiB)
STARTS = {"roomy": (0.5, 256.0), "tight": (0.25, 128.0)}

frames = []
for start, (cpu, memory) in STARTS.items():
    for seed in SEEDS:
        table = pd.concat(
            [
                generate_trace(
                    kind,
                    minutes=MINUTES,
                    seed=seed,
                    cpu_request_cores=cpu,
                    memory_request_mib=memory,
                )
                for kind in KINDS
            ],
            ignore_index=True,
        )
        summary = summarize_replay(walk_forward(table))
        frames.append(summary.assign(start=start))

result = (
    pd.concat(frames)
    .groupby(["start", "strategy", "workload"])
    .agg(
        cpu_short_mean=("cpu_shortfall_share_mean", "mean"),
        cpu_short_max=("cpu_shortfall_share_max", "max"),
        mem_short_rate=("memory_shortfall_rate", "mean"),
        cpu_change_cores=("cpu_change_cores_mean", "mean"),
        mem_change_mib=("memory_change_mib_mean", "mean"),
    )
    .round(3)
    .reset_index()
)

lines = [
    "# Benchmark results (SYNTHETIC data, not real measurements)",
    "",
    f"Command: python scripts/benchmark.py. Seeds: {len(SEEDS)}. "
    f"Minutes per trace: {MINUTES}.",
    f"Starting requests (CPU cores, memory MiB): {STARTS}.",
    "",
    "| " + " | ".join(result.columns) + " |",
    "|" + "---|" * len(result.columns),
]
lines += ["| " + " | ".join(map(str, row)) + " |" for row in result.itertuples(index=False)]
lines += [
    "",
    "## Findings (seeds 0-4, synthetic only)",
    "",
    "- Spiky CPU: recommended requests are exceeded in about 10% of future minutes, "
    "even though the request is raised. The 80%-of-highest-sample floor is below the spike.",
    "- Growing memory, tight start: the future peak exceeds the recommendation in "
    "about a third of cuts. A leak is not predicted from past peaks.",
    "- baseline and memory_p99 give the same results here, so this benchmark "
    "does not show either one is better.",
    "- Not covered: collection gaps, real workloads, limits.",
]
text = "\n".join(lines) + "\n"
Path("docs/benchmark-results.md").write_text(text, encoding="utf-8")
print(text)
