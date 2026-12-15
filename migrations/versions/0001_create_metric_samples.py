"""Create metric_samples

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "metric_samples",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("cluster", sa.String(length=253), nullable=False),
        sa.Column("namespace", sa.String(length=253), nullable=False),
        sa.Column("workload", sa.String(length=253), nullable=False),
        sa.Column("pod", sa.String(length=253), nullable=False),
        sa.Column("container", sa.String(length=253), nullable=False),
        sa.Column("sampled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cpu_usage_cores", sa.Double(), nullable=True),
        sa.Column("memory_usage_bytes", sa.Double(), nullable=True),
        sa.Column("cpu_request_cores", sa.Double(), nullable=True),
        sa.Column("cpu_limit_cores", sa.Double(), nullable=True),
        sa.Column("memory_request_bytes", sa.Double(), nullable=True),
        sa.Column("memory_limit_bytes", sa.Double(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "cluster",
            "namespace",
            "pod",
            "container",
            "sampled_at",
            name="uq_metric_samples_identity",
        ),
    )
    op.create_index(
        "ix_metric_samples_workload_time",
        "metric_samples",
        ["cluster", "namespace", "workload", "container", "sampled_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_metric_samples_workload_time", table_name="metric_samples")
    op.drop_table("metric_samples")
