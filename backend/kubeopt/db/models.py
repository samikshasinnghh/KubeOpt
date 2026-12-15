"""Database tables."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Double,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class MetricSample(Base):
    """One container's usage, requests and limits at one minute."""

    __tablename__ = "metric_samples"
    __table_args__ = (
        UniqueConstraint(
            "cluster",
            "namespace",
            "pod",
            "container",
            "sampled_at",
            name="uq_metric_samples_identity",
        ),
        Index(
            "ix_metric_samples_workload_time",
            "cluster",
            "namespace",
            "workload",
            "container",
            "sampled_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    cluster: Mapped[str] = mapped_column(String(253))
    namespace: Mapped[str] = mapped_column(String(253))
    workload: Mapped[str] = mapped_column(String(253))
    pod: Mapped[str] = mapped_column(String(253))
    container: Mapped[str] = mapped_column(String(253))
    sampled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cpu_usage_cores: Mapped[float | None] = mapped_column(Double)
    memory_usage_bytes: Mapped[float | None] = mapped_column(Double)
    cpu_request_cores: Mapped[float | None] = mapped_column(Double)
    cpu_limit_cores: Mapped[float | None] = mapped_column(Double)
    memory_request_bytes: Mapped[float | None] = mapped_column(Double)
    memory_limit_bytes: Mapped[float | None] = mapped_column(Double)
