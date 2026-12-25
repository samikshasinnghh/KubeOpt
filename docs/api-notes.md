# API notes (Phase 17)

All endpoints are read-only. KubeOpt never changes a cluster in v1.

- GET /api/v1/strategies: the strategy names with memory_percentile and
  min_coverage_to_act.
- GET /api/v1/recommendations: namespace (required), cluster, hours, workload,
  strategy (baseline or memory_p99). One row per workload and container, with
  the same 18 columns as the command-line report. Missing numbers are null.
- GET /api/v1/replay: summary per strategy and workload, averaged over three
  cut points. With synthetic=true it replays made-up traces and the response
  says "synthetic": true. Without it, namespace is required and stored data is
  used. Stored data is usually too thin to replay (coverage 11 to 13%, measured
  2026-12-25), so many rows will be null.

Errors use the existing JSON shape: 404 not_found when nothing is stored,
422 validation_failed for an unknown strategy or a missing namespace, 503
dependency_unavailable when the database is down.

The tests replace the database loader with synthetic tables, so they need
neither Docker nor PostgreSQL. Real recommendations are still "wait" until
coverage reaches 50%.