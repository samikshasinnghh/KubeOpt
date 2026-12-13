import logging
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from kubeopt.config import get_settings
from kubeopt.errors import DependencyUnavailableError

logger = logging.getLogger(__name__)


@lru_cache
def get_engine() -> Engine:
    """One shared engine (connection pool) for the whole app."""
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,  # drop dead connections instead of failing on them
        connect_args={"connect_timeout": 5},
    )


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: gives a route one session and closes it afterwards."""
    with get_sessionmaker()() as session:
        yield session


def check_database() -> None:
    """Raise DependencyUnavailableError if the database can't answer SELECT 1."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.error("Database check failed: %s", exc)
        raise DependencyUnavailableError("database is unreachable") from exc
