# Storage notes

Phase 7: collector tables are saved to PostgreSQL so history survives Prometheus (2 day retention, lost on a server Pod restart). Numbers below are from the local kind cluster and the four sample workloads.

## The table

metric_samples has one row per container per minute. Columns: id, cluster, namespace, workload, pod, container, sampled_at (timestamp with time zone, UTC), cpu_usage_cores, memory_usage_bytes, cpu_request_cores, cpu_limit_cores, memory_request_bytes, memory_limit_bytes.

- The six value columns can be empty. A container may have no limit or no request, and the collector uses an outer join, so a row can have CPU but no memory.
- Unique key: cluster, namespace, pod, container, sampled_at.
- Index: cluster, namespace, workload, container, sampled_at, for reading one workload over a time range.
- The cluster column is there for the future Clusters page. For now every row says kind-kubeopt.

## Migrations

Alembic is set up in migrations/ with alembic.ini at the repo root. The address comes from KubeOpt settings, not from alembic.ini. Migration 0001 creates metric_samples. Run alembic upgrade head from the repo root.

## Saving and loading (backend/kubeopt/storage.py)

- save_samples is an upsert in batches of 1000. If a row with the same unique key exists, its values are updated. It does not commit; the caller does.
- load_samples returns the same columns as the collector table, filtered by cluster, namespace, a time range and optionally a workload.
- Empty values become NULL when saved and NaN when loaded.

## A flaw found and fixed

The collector used the raw clock time as the start of its window, so timestamps looked like 1797367418.883 and two runs never lined up. Repeat saves would have created near-duplicates. The collector now rounds the window down to whole minutes (align_window), so every run asks for the same timestamps.

## Checked against the cluster (measured)

- 44 rows collected (4 Pods x 11 points), all timestamps whole minutes.
- First save: 44 rows in the table. Second save of the same data: still 44.
- Loading the saved rows gave the same shape and the same values as the collector table.

## Tests

- Window rounding tests need nothing running.
- Storage tests need the real PostgreSQL, because the upsert is Postgres-specific. Each test runs in a transaction that is rolled back, so stored data is never touched. They skip if the database is not running or the table does not exist.

## Limits and open gaps

- Nothing runs the collector on a schedule yet. Stored history is only what we saved by hand. Prometheus keeps 2 days, so regular collection is needed before analysis has real history.
- The unique key includes the Pod name, so a restarted Pod gets new rows. The workload column links them.
- The workload name is the Pod name with its last two parts removed. It is right for Deployments only.
- No cleanup of old rows. History is kept forever in v1.
- One wide table repeats text on every row. Fine at this size (4 containers is 5760 rows a day, calculated). Revisit if KubeOpt grows far past that.
