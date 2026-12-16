# Profile notes

Phase 9: label each workload by the shape of its stored history. Everything below is from the same 917 rows for the four sample workloads on the local kind cluster, so it shows the method, not general findings.

## Shape measures (kubeopt/profile_shape.py)

For each workload and container, from recorded CPU minutes only:

- cpu_cv: standard deviation divided by the average.
- peak_to_median: p99 divided by the median.
- idle_share: share of minutes below 5 percent of the CPU request.
- two-level test: sort the values and find the biggest jump between neighbours. It returns the jump as a share of the full range, the middle of the jump, and the share of minutes below it. Both sides need at least 10 values. This is a simple home-made test, not a standard statistical one.
- days_covered and daily_pattern_strength: the number of full 24 hour periods in the history, and how much the hourly averages differ across the day. The strength is only computed with at least 3 full days and at least 10 points in every hour of the day.

Measured values:

- memory-heavy: cv 9.051, idle share 1.000. Peak to median 364.8 means nothing because the median is about 0.
- periodic: cv 0.888, peak to median 2.002, idle share 0.395, two-level gap 0.291 (split at 0.07 cores, 39.5 percent of minutes below).
- spiky: cv 0.109, peak to median 1.239, gap 0.043.
- steady: cv 0.111, peak to median 1.204, gap 0.024.
- Daily pattern strength is empty for all four, because none has 3 full days.

## A bug found and fixed

The first version counted the calendar dates touched, not the days of history. Steady spans 33.6 hours across 3 dates, so it was given days_covered 3 and a daily strength of 0.050 that it had not earned. It now counts full 24 hour periods (steady has 1), and the strength stays empty until there are 3.

## The classifier (kubeopt/profile_classify.py)

Rules run in this order and the first match wins. The thresholds are starting choices, not validated standards.

- idle: CPU below 5 percent of the request in at least 90 percent of recorded minutes.
- two levels: the jump is at least 20 percent of the range and at least 15 percent of minutes are on the low side. If at least 75 percent of minutes are low it is spiky, otherwise bimodal.
- variable: cv of at least 0.5, or p99 at least 3 times the median.
- steady: everything else.

Memory is labelled flat when the middle 90 percent of values (5th to 95th percentile) spans less than 5 percent of the median, and varying otherwise. Growth over time, such as a leak, is not tested separately yet.

Confidence follows the data quality status: ok is normal, limited is low, insufficient is very low. Every label comes with its reason in words and with caveats.

## Two rules that changed after testing

- Memory first used the standard deviation, and one odd reading made memory-heavy look varying. The spread of the middle 90 percent cannot be moved by one point. I never inspected the raw rows to see the odd reading.
- A synthetic workload with a 1 core spike every 6 minutes was first labelled bimodal, the same as periodic. Splitting on how much of the time CPU is low fixed it: spike patterns became spiky, and periodic stayed bimodal.

## Checked against the designed workloads (measured)

- memory-heavy: designed idle, classified idle.
- periodic: designed bimodal, classified bimodal. Its idle share was 0.395, not the 0.5 I expected, so about 10 percent of minutes sit between the two levels. I did not find out why.
- steady: designed steady, classified steady.
- spiky: designed spiky, classified steady. This is wrong. The real 5 second bursts never reach the data, because each stored point is a 2 minute average sampled once a minute.
- 3 of 4 CPU labels match the design. All four memory labels match.
- Synthetic spikes that are visible in the data (made-up numbers): a spike every 10 minutes and every 6 minutes were both labelled spiky. So the miss on the real spiky workload comes from the data, not from the rules.
- Every workload has low or very low confidence, because none passes the data quality check.

## Limits

- Bursts shorter than about 2 minutes are invisible. A workload labelled steady may still be spiky.
- A batch job that is busy a small share of the time looks the same as a spike pattern and would be labelled spiky.
- On a bimodal workload the median and average describe neither level.
- Nothing here can show a daily rhythm until there are at least 3 full days of history with no large gaps.
- The profile uses CPU shape only. Whether a recommender should size for the peak depends on the strategy in the next phases.
- numpy is used directly and comes with pandas. It is not listed separately in pyproject.toml.
