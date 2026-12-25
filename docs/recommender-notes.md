# Recommender notes (Phases 10 and 12)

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

## Risk bounds (Phase 12)

The percentile number can be too low for a risky workload. Risk bounds add
guard rails. Every bound can only raise a number, never lower it, and
increases are never capped. All values are starting choices, not validated.

- Max decrease, CPU: the request may not drop below 50% of the current one.
- Max decrease, memory: the request may not drop below 70% of the current
  one (a drop of at most 30%). Memory gets the tighter limit because running
  out of memory kills the process, while a CPU shortage only slows it down.
- Peak floor, CPU labelled spiky or bimodal: at least 80% of the highest
  sample.
- Peak floor, CPU labelled variable: at least 60% of the highest sample.
- Varying memory: headroom 1.30 instead of 1.20.
- steady, idle, flat and unknown profiles get no shape bound.

If two bounds apply, the one giving the larger number is named. The actions
are computed from the bounded numbers. The data quality gate still runs last,
so "wait" and "none" behave as before.

Each row has four extra columns: cpu_bound and memory_bound (none, or the
rule that raised the number) and cpu_unbounded_cores and memory_unbounded_mib
(the number before bounding). The row caveats name the rule and the unbounded
value. "python -m kubeopt.recommend --detail" prints one "bounds:" line per
row that has numbers.

The code is in risk_bounds.py (pure functions) and recommendations.py. The
settings are in RecommenderSettings.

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

### With the risk bounds (2026-12-20, about 2440 rows)

All four workloads were still limited, with coverage of 13% (17% for steady),
so every action was "wait". The bounds changed the numbers shown:

- memory-heavy CPU: unbounded 0.01 cores, raised to 0.05 by max_decrease
  (current request 0.100).
- periodic, spiky and steady memory: unbounded 32 MiB, raised to 48 MiB by
  max_decrease (current request 64 MiB). The workloads use about 3.6 MiB, so
  the 32 MiB floor alone would have halved the request.
- No peak floor fired. The spiky workload showed no CPU bound, so the
  classifier did not label it spiky in this data (my inference). One sample
  per minute hides its bursts. The peak floor is proven only by the made-up
  tests, not on real data.

### After the outage (2026-12-25, 5052 rows)

Scheduled collection (every 6 hours, Windows Task Scheduler) saved rows on
20, 21 and 22 December. From the 22 December 18:00 run on, every run failed
or never finished, because Docker Desktop and WSL hung and the cluster was
not ready. After a Windows restart, Prometheus was healthy again and a manual
run saved only 4 new rows. Prometheus has no data for the hours it was not
running, so nothing can fill that hole. The longest gap is now 5086 minutes
(about 3.5 days) and steady coverage is 11%. Every row still says "wait".

## Strategy comparison (Phase 13)

Two new settings: memory_percentile (1.0 = highest sample, the default) and
min_coverage_to_act (the 50% rule, now a setting; the function argument still
overrides it). strategies.py holds named settings sets: baseline (the
defaults) and memory_p99 (memory from the 99th percentile, which ignores one
odd reading in a hundred). compare_strategies runs them on the same table and
returns one row per strategy, workload and container.

The comparison shows how the numbers differ. It does not show which one is
safer: that needs the replay phases. memory_p99 can under-provision if the
true peak is a rare spike, so it is not the default.

## Known limits

- One sample per minute hides short bursts. The spiky workload shows this.
  The highest sample is not the true peak.
- The peak floor uses the highest sample. CPU samples are 2 minute averages,
  so the true peak is higher. The floor lowers the risk and does not remove it.
- The gaps come from cluster uptime, not from the collector. A scheduled
  collect job cannot fill them, because Prometheus has no data for those
  hours (it keeps 2 days, in an emptyDir). Longer continuous running of the
  cluster is the real fix.
- The bounds only raise numbers, so they can over-provision. Whether the
  values are right needs the backtesting phases.
- The bound tests use made-up numbers (synthetic).
- The memory floor, the headroom values, the bound values and the 50%
  coverage rule are untested choices.
- Memory from the highest sample can be inflated by one outlier. A p99
  variant is available as the memory_p99 strategy (Phase 13), not the default.