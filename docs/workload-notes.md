# Workload notes

Phase 5: four sample workloads in the workloads namespace on the local kind cluster. All run python:3.13-alpine with small loops. The requests and limits are test setups, not recommendations. The numbers are one snapshot, so they show the method, not general findings. Averages shift a little between windows.

## The four workloads

- steady: burns CPU 0.1 s then sleeps 0.9 s. Requests 200m CPU / 64Mi memory, limits 500m / 128Mi.
- spiky: idles 25 s then burns CPU for 5 s. Requests 200m / 64Mi, limits 1000m / 128Mi.
- memory-heavy: holds a 150 MiB block, almost no CPU. Requests 100m / 256Mi, limits 500m / 384Mi.
- periodic: 5 minutes busy (0.5 s burn, 0.5 s sleep), then 5 minutes idle. Requests 250m / 64Mi, limits 1000m / 128Mi.

## Results

CPU is the 5 minute average rate. Memory is container_memory_working_set_bytes. Both measured. The ratios are calculated.

- steady: CPU 0.0753 cores (about 38 percent of request), memory 3.60 MiB (about 5.6 percent).
- spiky: CPU 0.1627 cores (about 81 percent of request), memory 3.59 MiB (about 5.6 percent).
- memory-heavy: CPU about 0.0000037 cores (about 0 percent), memory 153.89 MiB (about 60 percent of request).
- periodic: CPU 0.1752 cores (about 70 percent of request), memory 3.61 MiB (about 5.6 percent).

Earlier single readings were steady 0.0701 and spiky 0.1402 cores. The values move with the window, so they are not exact constants.

## What the data shows

- Design targets were not met exactly. steady was designed for 0.1 cores and measured 0.07 to 0.075. I have not verified why. A possible cause is limited CPU time inside the Docker Desktop VM.
- spiky: the 2 minute peak was 0.1895 cores (measured), far below the real burst, which was designed for up to 1 core. Prometheus here samples cAdvisor once a minute (5 samples in 5 minutes, calculated as 60 s apart), so a 5 second burst is averaged away.
- periodic: the graph showed a busy level of about 0.47 to 0.49 cores (read by eye from the graph) and a drop to about 0 when idle. The peak is about 190 percent of the 250m request, while the average is about 70 percent. A recommender that looks only at averages would under-provision this workload.
- memory-heavy: memory is steady at about 60 percent of its request. Memory cannot be squeezed like CPU, because going over the limit means OOMKilled.

## Limits of this data

- One snapshot. No long history yet, so no real percentiles.
- One scrape per minute hides short bursts. KubeOpt must treat short spikes as an unknown, not as zero risk.
- Prometheus shows UTC in the graph axis. The local clock is 5 hours 30 minutes ahead.
- Persistence is off, so restarting the Prometheus Pod wipes this history.

## Why this matters for KubeOpt

- Average-based recommendations fail on spiky and periodic workloads.
- The backtesting harness is needed to show that, with evidence, instead of assuming it.
