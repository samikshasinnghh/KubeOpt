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
- Minimum coverage to act: 50% of the minutes in the history span.
- Missing usage values are dropped first. No data gives no number.

## Data quality gate

The recommender uses the same verdict as the data quality check.

- insufficient: no numbers, both actions "none", reasons shown.
- limited, coverage below 50%: numbers shown for information only. Every
  action that would be given becomes "wait".
- limited, coverage 50% or more: numbers and actions reported. A memory
  decrease is never advised: the action becomes "wait", because a gap in the
  history may hide the peak.
- ok: numbers and actions reported normally.

Actions: increase, decrease, keep, wait, none.

## Runs on the stored data (measured, namespace workloads)

First run, 917 rows: memory-heavy, periodic, spiky were insufficient (92 to
102 recorded minutes). steady was limited (31% coverage). Its memory usage
was a flat 3.6 MiB, so the 32 MiB floor decided the result.

After a 168 hour backfill from Prometheus, 2394 rows: all four workloads are
limited, with 7% coverage (13% for steady) and a longest gap of 2178 minutes.
The first version of the gate still gave CPU increases and decreases on this
data, which is why the coverage rule above was added.

Rows per day are about 155 to 181 on the days the cluster ran, against 1440
possible, and none on 2026-12-19. The history comes only from the hours the
laptop, Docker and the cluster were running.

## Known limits

- One sample per minute hides short bursts. The spiky workload shows this.
  The highest sample is not the true peak.
- The gaps come from cluster uptime, not from the collector. A scheduled
  collect job cannot fill them, because Prometheus has no data for those
  hours. Longer continuous running of the cluster is the real fix.
- The memory floor, the headroom values and the 50% coverage rule are
  untested choices.
- Memory from the highest sample can be inflated by one outlier. A p99
  variant is a candidate for the strategy comparison in Phase 13.
