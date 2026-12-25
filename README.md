# KubeOpt
### Kubernetes Rightsizing Recommender with Backtesting Harness

KubeOpt is a **recommendation-only Kubernetes rightsizing system** that helps engineers identify potentially over-provisioned CPU and memory resources. It analyzes workload metrics and produces risk-bounded recommendations without automatically changing cluster resources.

## Why KubeOpt?

Kubernetes workloads are often allocated more CPU and memory than they actually consume. This can waste cluster capacity. Reducing resource allocations without understanding workload behaviour, however, can affect application reliability.

KubeOpt was built to help engineers make more informed decisions by combining historical workload metrics, resource profiling, recommendation strategies and backtesting.

## How it works

1. **Collect metrics** — Prometheus gathers Kubernetes workload and container metrics.
2. **Store history** — collected samples are stored in PostgreSQL for analysis.
3. **Profile workloads** — KubeOpt examines historical CPU and memory usage and data quality.
4. **Generate recommendations** — configurable strategies produce risk-bounded resource recommendations.
5. **Evaluate before applying** — historical replay and strategy comparison help assess recommendation behaviour.
6. **Explore results** — a FastAPI backend exposes the functionality to a dashboard and API clients.

> **Safety by design:** KubeOpt provides recommendations only. It does not automatically modify Kubernetes resource requests or limits. Synthetic replay results are labelled as synthetic and should not be confused with measured cluster data.

## Dashboard

![KubeOpt dashboard preview](docs/images/kubeopt-dashboard-preview.png)

The dashboard provides access to recommendations, stored replay and synthetic replay views.

## Features

- Kubernetes workload metrics collection through Prometheus.
- PostgreSQL-backed storage of historical metric samples.
- CPU and memory workload profiling.
- Data-quality checks and coverage-aware recommendation safeguards.
- Risk-bounded rightsizing recommendations.
- Comparison of recommendation strategies.
- Historical replay and synthetic trace generation.
- FastAPI endpoints for strategies, recommendations and replay.
- Read-only dashboard and end-to-end checks.
- Docker-based application packaging and a Helm chart for Kubernetes deployment.

## Technology stack

| Area | Technologies |
|---|---|
| Backend and API | Python, FastAPI |
| Data and analysis | Pandas, NumPy |
| Database and migrations | PostgreSQL, SQLAlchemy, Alembic |
| Monitoring | Prometheus, kube-state-metrics, cAdvisor |
| Containers | Docker |
| Kubernetes | Kubernetes, Kind |
| Packaging and deployment | Helm |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest, end-to-end PowerShell checks |

## Run locally

### Prerequisites

- Docker Desktop
- Git

### Start the application

From the repository root:

```powershell
docker compose up -d --build --wait
```

Open the dashboard:

```text
http://localhost:8000/dashboard
```

Check the API health endpoint:

```text
http://localhost:8000/health
```

To stop the Compose services:

```powershell
docker compose down
```

## Kubernetes and Helm

The Helm chart is located at:

```text
deploy/helm/kubeopt
```

Validate the chart from the repository root:

```powershell
helm lint .\deploy\helm\kubeopt
```

The project has also been tested in a local Kind cluster. The application Helm release is named `kubeopt` in the `kubeopt` namespace.

## API endpoints

The implemented API includes:

- `GET /health` — application health.
- `GET /api/v1/strategies` — available recommendation strategies.
- `GET /api/v1/recommendations` — stored recommendations.
- `GET /api/v1/replay` — replay evaluation.

The dashboard is served at `/dashboard`.

## Validation

The end-to-end script is:

```powershell
.\scripts\e2e.ps1
```

The completed end-to-end run reported:

- PASS — strategies
- PASS — recommendations from stored data
- PASS — synthetic replay is labelled
- PASS — dashboard

The Helm chart also passed `helm lint`. The local Kind cluster nodes were reported Ready, and the KubeOpt Helm release was reported as deployed.

## Project boundary

KubeOpt is a decision-support tool, not an automatic autoscaler or cluster mutator. Recommendations are intended for engineer review before any resource changes are made. Results depend on the quality and coverage of available metrics; synthetic replay data is explicitly distinguished from stored workload observations.

## Repository structure

```text
backend/                 FastAPI application, analysis and tests
docs/                    Project and technical documentation
deploy/
  helm/kubeopt/          KubeOpt Helm chart
  k8s/                   Kubernetes workload manifests
migrations/              Database migrations
scripts/                 Collection, safety and end-to-end scripts
```

---

Built as an iterative, AI-assisted / vibe-coded engineering project, with implementation decisions refined through testing, debugging and validation.
