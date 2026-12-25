# Benchmark results (SYNTHETIC data, not real measurements)

Command: python scripts/benchmark.py. Seeds: 5. Minutes per trace: 4320.
Starting requests (CPU cores, memory MiB): {'roomy': (0.5, 256.0), 'tight': (0.25, 128.0)}.

| start | strategy | workload | cpu_short_mean | cpu_short_max | mem_short_rate | cpu_change_cores | mem_change_mib |
|---|---|---|---|---|---|---|---|
| roomy | baseline | synthetic-growing | 0.0 | 0.0 | 0.0 | -0.25 | -64.0 |
| roomy | baseline | synthetic-periodic | 0.0 | 0.0 | 0.0 | -0.1 | -64.0 |
| roomy | baseline | synthetic-spiky | 0.1 | 0.1 | 0.0 | 0.379 | -64.0 |
| roomy | baseline | synthetic-steady | 0.0 | 0.0 | 0.0 | -0.25 | -64.0 |
| roomy | memory_p99 | synthetic-growing | 0.0 | 0.0 | 0.0 | -0.25 | -64.0 |
| roomy | memory_p99 | synthetic-periodic | 0.0 | 0.0 | 0.0 | -0.1 | -64.0 |
| roomy | memory_p99 | synthetic-spiky | 0.1 | 0.1 | 0.0 | 0.379 | -64.0 |
| roomy | memory_p99 | synthetic-steady | 0.0 | 0.0 | 0.0 | -0.25 | -64.0 |
| tight | baseline | synthetic-growing | 0.0 | 0.0 | 0.333 | -0.01 | 32.0 |
| tight | baseline | synthetic-periodic | 0.0 | 0.0 | 0.0 | 0.15 | 0.0 |
| tight | baseline | synthetic-spiky | 0.1 | 0.1 | 0.0 | 0.629 | 0.0 |
| tight | baseline | synthetic-steady | 0.0 | 0.0 | 0.0 | -0.01 | 0.0 |
| tight | memory_p99 | synthetic-growing | 0.0 | 0.0 | 0.333 | -0.01 | 32.0 |
| tight | memory_p99 | synthetic-periodic | 0.0 | 0.0 | 0.0 | 0.15 | 0.0 |
| tight | memory_p99 | synthetic-spiky | 0.1 | 0.1 | 0.0 | 0.629 | 0.0 |
| tight | memory_p99 | synthetic-steady | 0.0 | 0.0 | 0.0 | -0.01 | 0.0 |

## Findings (seeds 0-4, synthetic only)

- Spiky CPU: recommended requests are exceeded in about 10% of future minutes, even though the request is raised. The 80%-of-highest-sample floor is below the spike.
- Growing memory, tight start: the future peak exceeds the recommendation in about a third of cuts. A leak is not predicted from past peaks.
- baseline and memory_p99 give the same results here, so this benchmark does not show either one is better.
- Not covered: collection gaps, real workloads, limits.
