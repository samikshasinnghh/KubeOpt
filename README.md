# KubeOpt

Kubernetes rightsizing recommender with a backtesting harness.

KubeOpt reads how much CPU and memory Kubernetes workloads actually use, compares that
with what they were given, proposes new allocations, and evaluates those proposals
against historical usage before an engineer trusts them. It is recommendation-only:
it never modifies a cluster.

Rightsizing tools already exist. KubeOpt's focus is a reproducible, honest evaluation
methodology. See [docs/methodology.md](docs/methodology.md).

## Status

Early development. Implemented so far:

- FastAPI service with typed configuration, logging, and error handling
- Liveness (`/health`) and readiness (`/health/ready`) endpoints
- PostgreSQL via Docker Compose
- Automated tests

Not built yet: metrics collection, analysis, recommendations, backtesting, dashboard.

## Run locally

Requires Python 3.11+ and Docker.

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -e ".[dev]"
    copy .env.example .env
    docker compose up -d
    uvicorn kubeopt.main:app --reload

Then open http://127.0.0.1:8000/health/ready. If port 8000 is busy, add `--port 8010`.

The development database is exposed on host port 55432.

## Test

    pytest

## Project layout

- `backend/kubeopt/` application code
- `backend/tests/` tests
- `docs/` design and methodology
