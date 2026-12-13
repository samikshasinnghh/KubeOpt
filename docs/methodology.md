# KubeOpt Methodology

This document defines how KubeOpt labels and evaluates results. Code must follow it.
If code and this document disagree, one of them is wrong and must be fixed.

## 1. Result labels

Every number KubeOpt shows carries exactly one label.

| Label | Meaning | Example |
|---|---|---|
| Measured | Read directly from the cluster or Prometheus | Observed P95 CPU usage; historical throttle ratio; observed OOM restarts |
| Calculated | Exact arithmetic on measured values or configuration | Requested cores saved = current request - proposed request |
| Estimated | A proxy computed under stated assumptions | Share of time usage would have exceeded a proposed limit |
| Predicted | Output of a forecasting model about future behaviour | Forecast peak memory for the next 7 days |

Rules:
- Never present an estimated or predicted value as measured.
- Every estimate states its assumptions next to the number.
- No savings figure is shown in money unless the user supplies prices.

## 2. What historical data cannot prove

1. CPU usage is censored by the old limit. If a container was throttled at a 1-core limit,
   we observed at most 1 core, not its true demand.
2. Scrape interval hides short spikes. A memory spike between two scrapes is invisible.
3. A different allocation changes behaviour. Garbage collection, caching, and autoscaling
   can react to a new limit, so replay cannot prove what would have happened.
4. CPU throttling happens in short scheduler windows (typically 100 ms). Metrics sampled
   every few seconds or minutes cannot resolve it.

KubeOpt therefore never claims that replay reproduces alternate behaviour. It reports
how often historical usage would have exceeded a proposed allocation, and labels that
an estimate.

## 3. CPU and memory are different

- CPU is compressible. Exceeding a CPU limit causes throttling (slowdown).
- Memory is not compressible. Exceeding a memory limit causes an OOM kill (restart).

Recommendations and risk checks treat the two separately.

## 4. Backtesting method

KubeOpt uses walk-forward evaluation:
1. Choose a cut-off time t.
2. Generate a recommendation using only data before t.
3. Evaluate it on the window after t, which the recommender never saw.

An experiment is reproducible: it records the data window, strategy and parameters,
and code version, and re-running it must give identical results.

## 5. Controlled experiments

Replay estimates are checked against reality in a test cluster. A load generator runs
against a test workload under different limits, and real throttling and OOM events are
measured. Any statement about estimator accuracy comes from these measurements.

## 6. Reporting rules

- No performance, savings, or accuracy figure is published unless produced by a
  recorded run of this project.
- Results where a strategy does not beat a simple baseline are reported as such.
