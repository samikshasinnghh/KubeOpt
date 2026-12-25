"""Read-only endpoints: recommendations, strategies and replay. Nothing is changed."""

import json
import logging
import time

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from kubeopt.db.session import get_session
from kubeopt.errors import (
    DependencyUnavailableError,
    NotFoundError,
    ValidationFailedError,
)
from kubeopt.recommendations import build_recommendations
from kubeopt.replay import DEFAULT_CUT_FRACTIONS, summarize_replay, walk_forward
from kubeopt.storage import load_samples
from kubeopt.strategies import STRATEGIES
from kubeopt.synthetic import KINDS, generate_trace

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["recommendations"])

SYNTHETIC_MINUTES = 4320


def _records(frame: pd.DataFrame) -> list:
    """Rows as plain dicts. Missing numbers become null."""
    return json.loads(frame.to_json(orient="records"))


def load_table(session, cluster, namespace, hours, workload) -> pd.DataFrame:
    """Stored samples (all history unless hours is given)."""
    end = time.time()
    start = 0.0 if hours is None else end - hours * 3600
    try:
        return load_samples(session, cluster, namespace, start, end, workload)
    except SQLAlchemyError as exc:
        logger.error("Loading samples failed: %s", exc)
        raise DependencyUnavailableError("database is unreachable") from exc


def _stored_table(session, cluster, namespace, hours, workload) -> pd.DataFrame:
    table = load_table(session, cluster, namespace, hours, workload)
    if table.empty:
        raise NotFoundError("no stored data found for this cluster and namespace")
    return table


@router.get("/strategies")
def list_strategies() -> dict:
    """The available recommendation strategies and their main settings."""
    return {
        "strategies": [
            {
                "name": name,
                "memory_percentile": settings.memory_percentile,
                "min_coverage_to_act": settings.min_coverage_to_act,
            }
            for name, settings in STRATEGIES.items()
        ]
    }


@router.get("/recommendations")
def get_recommendations(
    namespace: str = Query(..., min_length=1),
    cluster: str = "kind-kubeopt",
    hours: float | None = Query(None, gt=0),
    workload: str | None = None,
    strategy: str = "baseline",
    session: Session = Depends(get_session),
) -> dict:
    """One row per workload and container. Requests only: limits are not recommended."""
    if strategy not in STRATEGIES:
        raise ValidationFailedError(
            f"unknown strategy {strategy!r}; choose from {list(STRATEGIES)}"
        )
    table = _stored_table(session, cluster, namespace, hours, workload)
    result = build_recommendations(table, STRATEGIES[strategy])
    return {
        "synthetic": False,
        "cluster": cluster,
        "namespace": namespace,
        "strategy": strategy,
        "count": len(result),
        "recommendations": _records(result),
    }


@router.get("/replay")
def get_replay(
    synthetic: bool = False,
    namespace: str | None = Query(None, min_length=1),
    cluster: str = "kind-kubeopt",
    hours: float | None = Query(None, gt=0),
    workload: str | None = None,
    session: Session = Depends(get_session),
) -> dict:
    """Replay summary per strategy. With synthetic=true it uses made-up traces,
    and the response says so. Stored data is often too thin to replay."""
    if synthetic:
        table = pd.concat(
            [generate_trace(kind, minutes=SYNTHETIC_MINUTES) for kind in KINDS],
            ignore_index=True,
        )
    else:
        if namespace is None:
            raise ValidationFailedError("namespace is required unless synthetic=true")
        table = _stored_table(session, cluster, namespace, hours, workload)
    summary = summarize_replay(walk_forward(table))
    return {
        "synthetic": synthetic,
        "cuts": list(DEFAULT_CUT_FRACTIONS),
        "count": len(summary),
        "summary": _records(summary),
    }