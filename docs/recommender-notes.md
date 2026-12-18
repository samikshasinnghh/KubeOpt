# Recommender notes (Phase 10)

Recommendation only. KubeOpt never changes a cluster in v1. Requests are
recommended, limits are not.

## What it does

For each workload and container it reads stored samples, checks data quality,
and proposes a CPU request and a memory request. Samples from all Pods of a
workload are pooled, because a request is set per replica.

## Settings (starting choices, not validated)

- CPU: p90 of recorded usage x 1.15, floor 0.01 cores, rounded up to 0.01.
- Memory: highest sampled usage x 1.20, floor 32 MiB, rounded up to 16 MiB.
- Keep band: a recommendation within 10% of the current request is "keep".
- Missing usage values are dropped first. No data gives no number.

## Data quality gate

The recommender uses the same verdict as the data quality check.

- insufficient: no numbers, both actions "none", reasons shown.
- limited: numbers shown with a low-confidence caveat. A memory decrease is
  never advised: the action becomes "wait", because a gap in the history may
  hide the peak. CPU and memory increases are still reported.
- ok: numbers and actions reported normally.

Actions: increase, decrease, keep, wait, none.

## First run on the stored data (measured, 917 rows, namespace workloads)

- memory-heavy, periodic, spiky: insufficient (92 to 102 recorded minutes,
  16 to 17% coverage, longest gap 500 minutes).
- steady: limited (628 recorded minutes, 31% coverage, longest gap 632
  minutes). CPU p90 0.082 cores gave 0.10 against a request of 0.20.
  Memory usage was a flat 3.6 MiB, so the 32 MiB floor decided the result.

## Known limits

- One sample per minute hides short bursts. The spiky workload shows this.
  The highest sample is not the true peak.
- The history has long gaps because it came from short collection runs.
  More continuous collection is the real fix, not tuning.
- The memory floor and all headroom values are untested choices.
- Memory from the highest sample can be inflated by one outlier. A p99
  variant is a candidate for the strategy comparison in Phase 13.
