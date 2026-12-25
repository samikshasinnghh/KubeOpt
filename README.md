# KubeOpt

Kubernetes rightsizing recommender with a backtesting harness.

KubeOpt reads how much CPU and memory workloads use, compares that with their requests,
proposes new requests, and replays those proposals against later usage. It is
recommendation-only: it never changes workloads on its own.

Rightsizing tools already exist. KubeOpt's focus is a reproducible, honest evaluation.
See [docs/methodology.md](docs/methodology.md).

## Features

- Collection from Prometheus into PostgreSQL
- Data quality checks and workload profiling
- Risk-bounded recommendations for requests (not limits), with two strategies
- Historical replay and synthetic traces
- Read-only API and dashboard
- Docker Compose setup and a Helm chart for kind

## Flow

kind -> Prometheus -> collector -> PostgreSQL -> analysis -> recommender -> CLI, API, dashboard

## Run locally

Requires Python 3.11+ and Docker.

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -e ".[dev]"
    copy .env.example .env
    docker compose up -d --wait db
    alembic upgrade head
    docker compose up -d --build

Open http://127.0.0.1:8000/dashboard. A new database is empty, so only synthetic
replay shows results until data has been collected (see
[docs/collector-notes.md](docs/collector-notes.md)).

## Test

    pytest
    .\scripts\e2e.ps1          # needs the running API and collected data
    python scripts\benchmark.py

## Results and limitations

- [Benchmark results](docs/benchmark-results.md) are from synthetic data only.
- Spiky CPU and leaking memory can still exceed the recommended request.
- Real data covered only about 10 to 13% of minutes (measured 2026-12-25), so real
  recommendations are marked "wait" and are not evidence of safety or savings.
- Safety evaluation in kind: [docs/safety-notes.md](docs/safety-notes.md).
- The database password in docker-compose.yml is for local development only.
