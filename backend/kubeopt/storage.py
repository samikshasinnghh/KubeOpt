"""Save collector tables to PostgreSQL and load them back."""

from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from kubeopt.db.models import MetricSample

VALUE_COLUMNS = [
    "cpu_usage_cores",
    "memory_usage_bytes",
    "cpu_request_cores",
    "cpu_limit_cores",
    "memory_request_bytes",
    "memory_limit_bytes",
]
IDENTITY = ["namespace", "pod", "container", "timestamp"]
LOAD_COLUMNS = ["timestamp", "namespace", "pod", "container", "workload"] + VALUE_COLUMNS
BATCH_SIZE = 1000


def _to_datetime(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, tz=timezone.utc)


def _clean(value):
    return None if pd.isna(value) else float(value)


def save_samples(session: Session, cluster: str, table: pd.DataFrame) -> int:
    """Insert rows, or update them if the same sample already exists.

    Returns the number of rows submitted (inserted plus updated). The caller
    commits the session.
    """
    table = table.drop_duplicates(subset=IDENTITY, keep="last")
    rows = []
    for record in table.to_dict("records"):
        row = {
            "cluster": cluster,
            "namespace": record["namespace"],
            "workload": record["workload"],
            "pod": record["pod"],
            "container": record["container"],
            "sampled_at": _to_datetime(record["timestamp"]),
        }
        for column in VALUE_COLUMNS:
            row[column] = _clean(record[column])
        rows.append(row)

    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        stmt = pg_insert(MetricSample).values(batch)
        update = {c: stmt.excluded[c] for c in VALUE_COLUMNS + ["workload"]}
        stmt = stmt.on_conflict_do_update(
            constraint="uq_metric_samples_identity", set_=update
        )
        session.execute(stmt)
    return len(rows)


def load_samples(
    session: Session,
    cluster: str,
    namespace: str,
    start: float,
    end: float,
    workload: str | None = None,
) -> pd.DataFrame:
    """Read stored rows between start and end (unix seconds, inclusive).

    The result has the same columns as the collector's table.
    """
    stmt = select(MetricSample).where(
        MetricSample.cluster == cluster,
        MetricSample.namespace == namespace,
        MetricSample.sampled_at >= _to_datetime(start),
        MetricSample.sampled_at <= _to_datetime(end),
    )
    if workload is not None:
        stmt = stmt.where(MetricSample.workload == workload)
    stmt = stmt.order_by(
        MetricSample.workload,
        MetricSample.pod,
        MetricSample.container,
        MetricSample.sampled_at,
    )

    records = []
    for r in session.scalars(stmt):
        record = {
            "timestamp": r.sampled_at.timestamp(),
            "namespace": r.namespace,
            "pod": r.pod,
            "container": r.container,
            "workload": r.workload,
        }
        for column in VALUE_COLUMNS:
            record[column] = getattr(r, column)
        records.append(record)

    frame = pd.DataFrame(records, columns=LOAD_COLUMNS)
    frame["timestamp"] = frame["timestamp"].astype("float64")
    for column in VALUE_COLUMNS:
        frame[column] = frame[column].astype("float64")
    return frame
