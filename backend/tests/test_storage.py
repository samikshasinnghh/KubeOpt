import pandas as pd
import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from kubeopt.db.models import MetricSample
from kubeopt.db.session import get_engine
from kubeopt.storage import LOAD_COLUMNS, VALUE_COLUMNS, load_samples, save_samples

CLUSTER = "pytest-cluster"
OTHER_CLUSTER = "pytest-other"
COLUMNS = ["timestamp", "namespace", "pod", "container", "workload"] + VALUE_COLUMNS


@pytest.fixture
def session():
    """A database session whose changes are always rolled back."""
    engine = get_engine()
    try:
        with engine.connect() as probe:
            has_table = inspect(probe).has_table("metric_samples")
    except SQLAlchemyError:
        pytest.skip("PostgreSQL is not running")
    if not has_table:
        pytest.skip("table missing; run 'alembic upgrade head' first")

    connection = engine.connect()
    transaction = connection.begin()
    db_session = Session(bind=connection)
    try:
        yield db_session
    finally:
        db_session.close()
        transaction.rollback()
        connection.close()


def row(pod="web-1-abc", workload="web", timestamp=60.0, **values):
    base = {
        "timestamp": timestamp,
        "namespace": "demo",
        "pod": pod,
        "container": "web",
        "workload": workload,
        "cpu_usage_cores": 0.1,
        "memory_usage_bytes": 1000.0,
        "cpu_request_cores": 0.25,
        "cpu_limit_cores": 1.0,
        "memory_request_bytes": 4096.0,
        "memory_limit_bytes": 8192.0,
    }
    base.update(values)
    return base


def make_table(rows):
    return pd.DataFrame(rows, columns=COLUMNS)


def count(session, cluster=CLUSTER):
    return session.scalar(
        select(func.count())
        .select_from(MetricSample)
        .where(MetricSample.cluster == cluster)
    )


def test_save_then_load_round_trips(session):
    table = make_table([row(timestamp=60.0), row(timestamp=120.0, cpu_usage_cores=0.2)])

    save_samples(session, CLUSTER, table)
    loaded = load_samples(session, CLUSTER, "demo", 0, 200)

    assert list(loaded.columns) == LOAD_COLUMNS
    assert loaded["timestamp"].tolist() == [60.0, 120.0]
    assert loaded["cpu_usage_cores"].tolist() == pytest.approx([0.1, 0.2])
    assert loaded["memory_limit_bytes"].tolist() == pytest.approx([8192.0, 8192.0])


def test_saving_twice_does_not_duplicate_rows(session):
    table = make_table([row(timestamp=60.0), row(timestamp=120.0)])

    assert save_samples(session, CLUSTER, table) == 2
    assert save_samples(session, CLUSTER, table) == 2

    assert count(session) == 2


def test_saving_again_updates_the_existing_row(session):
    save_samples(session, CLUSTER, make_table([row(cpu_usage_cores=0.1)]))
    save_samples(session, CLUSTER, make_table([row(cpu_usage_cores=0.9)]))

    loaded = load_samples(session, CLUSTER, "demo", 0, 200)

    assert count(session) == 1
    assert loaded["cpu_usage_cores"].tolist() == pytest.approx([0.9])


def test_missing_values_are_stored_as_null(session):
    nan = float("nan")
    table = make_table([row(cpu_limit_cores=nan, memory_limit_bytes=nan)])

    save_samples(session, CLUSTER, table)
    loaded = load_samples(session, CLUSTER, "demo", 0, 200)

    stored = session.scalar(
        select(MetricSample.cpu_limit_cores).where(MetricSample.cluster == CLUSTER)
    )
    assert stored is None
    assert loaded["cpu_limit_cores"].isna().all()
    assert loaded["memory_limit_bytes"].isna().all()
    assert loaded["cpu_request_cores"].notna().all()


def test_load_filters_by_workload_and_time(session):
    table = make_table(
        [
            row(pod="a-1-abc", workload="a", timestamp=60.0),
            row(pod="a-1-abc", workload="a", timestamp=120.0),
            row(pod="a-1-abc", workload="a", timestamp=180.0),
            row(pod="b-1-abc", workload="b", timestamp=60.0),
        ]
    )
    save_samples(session, CLUSTER, table)

    only_a = load_samples(session, CLUSTER, "demo", 60, 120, workload="a")
    everything = load_samples(session, CLUSTER, "demo", 0, 200)

    assert only_a["workload"].tolist() == ["a", "a"]
    assert only_a["timestamp"].tolist() == [60.0, 120.0]
    assert len(everything) == 4


def test_load_with_no_rows_returns_an_empty_typed_table(session):
    loaded = load_samples(session, CLUSTER, "demo", 0, 100)

    assert len(loaded) == 0
    assert list(loaded.columns) == LOAD_COLUMNS
    assert str(loaded["timestamp"].dtype) == "float64"


def test_clusters_are_kept_apart(session):
    table = make_table([row()])

    save_samples(session, CLUSTER, table)
    save_samples(session, OTHER_CLUSTER, table)

    assert count(session, CLUSTER) == 1
    assert count(session, OTHER_CLUSTER) == 1
    assert len(load_samples(session, CLUSTER, "demo", 0, 200)) == 1
