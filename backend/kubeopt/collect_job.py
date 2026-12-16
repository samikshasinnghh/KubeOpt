"""Collect metrics from Prometheus and save them to PostgreSQL.

Run from the repo root:
    python -m kubeopt.collect_job --namespace workloads
"""

import argparse
import logging
import sys
import time

from kubeopt.collector import collect
from kubeopt.db.session import get_sessionmaker
from kubeopt.prometheus_client import PrometheusClient, PrometheusError
from kubeopt.storage import save_samples

logger = logging.getLogger("kubeopt.collect_job")


def run(
    prometheus_url: str,
    cluster: str,
    namespace: str,
    hours: float,
    step_seconds: int,
) -> int:
    """Collect the last `hours` hours and save them. Returns rows saved."""
    client = PrometheusClient(prometheus_url)
    end = time.time()
    table = collect(client, namespace, end - hours * 3600, end, step_seconds)
    if table.empty:
        logger.warning("Prometheus returned no data for namespace %s", namespace)
        return 0
    with get_sessionmaker()() as session:
        saved = save_samples(session, cluster, table)
        session.commit()
    return saved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect and save metrics.")
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--cluster", default="kind-kubeopt")
    parser.add_argument("--prometheus-url", default="http://localhost:9090")
    parser.add_argument("--hours", type=float, default=2.0)
    parser.add_argument("--step", type=int, default=60)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        saved = run(
            args.prometheus_url, args.cluster, args.namespace, args.hours, args.step
        )
    except PrometheusError as exc:
        logger.error("%s", exc)
        return 1
    logger.info(
        "Saved %d rows for namespace %s (cluster %s)", saved, args.namespace, args.cluster
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
