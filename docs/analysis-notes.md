# Analysis notes

Phase 8: the first analysis of stored history. Everything below is from 917 stored rows for the four sample workloads on the local kind cluster. It shows the method, not general findings.

## Collecting history

- python -m kubeopt.collect_job --namespace workloads collects the last 2 hours by default (--hours changes it) and saves it. Saving is repeatable, so re-running never duplicates rows.
- Prometheus keeps 2 days and the laptop sleeps, so history only grows while the machine is awake and someone runs the command. Nothing runs it on a schedule yet.
- A first save of the last 36 hours gave 917 rows: 95 memory-heavy, 92 periodic, 102 spiky and 628 steady recorded minutes (measured).

## What the stored history looks like (measured)

- memory-heavy, periodic and spiky: about 10 hours of span, only 16 to 17 percent of the minutes recorded, one gap of 500 minutes.
- steady: 33.6 hours of span, 31 percent recorded, 6 gaps, longest 632 minutes.
- The long gaps are most likely the laptop sleeping, which stops Prometheus scraping. I have not confirmed that.
- 6 to 7.5 percent of CPU values are missing, about 6 to 8 per gap. My guess that rate() loses 1 to 2 points per gap was wrong, and I do not know the cause yet.
- 0.6 to 1.1 percent of rows have an empty request, which I did not expect.

## Statistics (kubeopt/analysis.py)

CPU in cores, memory in MiB, all Pods of a workload pooled, recorded minutes only.

- memory-heavy: CPU average 0.0000, max 0.0039. Memory 153.9 at p50 to max, average 152.3.
- periodic: CPU average 0.2495, p50 0.2478, p90 0.4932, p95 0.4945, p99 0.4961, max 0.4973. Memory 3.6.
- spiky: CPU average 0.1640, p50 0.1646, p90 0.1886, p95 0.1926, p99 0.2039, max 0.2051. Memory 3.6.
- steady: CPU average 0.0723, p50 0.0728, p90 0.0822, p95 0.0846, p99 0.0876, max 0.0906. Memory 3.6.

## Usage against requests and limits (kubeopt/request_comparison.py)

Each minute is compared with the request in effect at that minute. Percentages are of the request.

- steady: CPU 36 / 42 / 45 percent (p50 / p95 / max), never above the request, 18 percent of the limit at most.
- spiky: CPU 82 / 96 / 103 percent, above the request in 2.1 percent of recorded minutes, 20.5 percent of the limit at most.
- periodic: CPU 99 / 198 / 199 percent, above the request in 50.0 percent of recorded minutes, 49.7 percent of the limit at most.
- memory-heavy: CPU about 0. Memory 60.1 percent of the request and 40.1 percent of the limit.
- steady, spiky and periodic memory: 5.6 percent of the request and 2.8 percent of the limit.

## Data quality (kubeopt/data_quality.py)

Each workload gets a status. insufficient: fewer than 360 recorded minutes, or less than 24 hours of span. limited: under 80 percent coverage, or a gap longer than 60 minutes. Otherwise ok. The thresholds are starting choices, not validated standards. With the current history memory-heavy, periodic and spiky are insufficient and steady is limited. No workload is ok.

## Limits and warnings

- A percentile can mislead when a workload has two modes. Periodic is idle half the time and about 198 percent of its request the other half. Its p50 of 99 percent matches almost no real minute. Phase 9 (profiling) has to detect this.
- Each point is a 2 minute average sampled once a minute. The max is the highest sampled value, not the true peak. For spiky the real burst, designed for up to 1 core, is invisible here.
- Share above request counts recorded minutes only, so it understates short bursts.
- Statistics pool all Pods of a workload. A rollout with two Pods at once would count both.
- Recommendations built on insufficient or limited history should say so and not present a confident number.
- numpy is used directly by data_quality.py. It comes with pandas and is not listed separately in pyproject.toml.
