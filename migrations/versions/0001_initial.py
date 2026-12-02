"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-02

Creates the ten tables (eight entity tables plus the uses_data and
dataset_dependency association tables) and the seven native PostgreSQL enum
types. Enum types are created once up front (checkfirst) and referenced by the
columns with create_type=False, so a type shared by multiple tables
(``severity``) is created exactly once.

This migration targets PostgreSQL. It is the single initial migration for a
pre-release schema that has not been deployed, so the two entities added during
reconciliation (data_source, pipeline_step) are folded in here rather than
stacked as a separate revision.
"""

from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


pipeline_status = postgresql.ENUM(
    "ACTIVE", "PAUSED", "DISABLED", name="pipeline_status", create_type=False
)
run_status = postgresql.ENUM(
    "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED", name="run_status", create_type=False
)
check_result_status = postgresql.ENUM(
    "PASS", "FAIL", "WARN", name="check_result_status", create_type=False
)
severity = postgresql.ENUM("LOW", "MEDIUM", "HIGH", "CRITICAL", name="severity", create_type=False)
incident_status = postgresql.ENUM(
    "OPEN", "INVESTIGATING", "RESOLVED", name="incident_status", create_type=False
)
data_role = postgresql.ENUM("INPUT", "OUTPUT", name="data_role", create_type=False)
source_status = postgresql.ENUM(
    "ACTIVE", "INACTIVE", "DEPRECATED", name="source_status", create_type=False
)

_ALL_ENUMS = (
    pipeline_status,
    run_status,
    check_result_status,
    severity,
    incident_status,
    data_role,
    source_status,
)


def _timestamp_columns() -> list:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "pipeline",
        sa.Column("pipeline_id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("status", pipeline_status, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *_timestamp_columns(),
        sa.UniqueConstraint("name", name="uq_pipeline_name"),
    )

    op.create_table(
        "data_source",
        sa.Column("source_id", sa.Integer(), primary_key=True),
        sa.Column("source_name", sa.String(length=200), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("source_location", sa.String(length=500), nullable=False),
        sa.Column("source_status", source_status, nullable=False),
        *_timestamp_columns(),
        sa.UniqueConstraint("source_name", name="uq_data_source_name"),
    )

    op.create_table(
        "dataset",
        sa.Column("dataset_id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("data_format", sa.String(length=50), nullable=False),
        sa.Column("storage_location", sa.String(length=500), nullable=False),
        sa.Column(
            "source_id",
            sa.Integer(),
            sa.ForeignKey("data_source.source_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        *_timestamp_columns(),
        sa.UniqueConstraint("name", name="uq_dataset_name"),
    )
    op.create_index("ix_dataset_source_id", "dataset", ["source_id"])

    op.create_table(
        "pipeline_step",
        sa.Column("step_id", sa.Integer(), primary_key=True),
        sa.Column(
            "pipeline_id",
            sa.Integer(),
            sa.ForeignKey("pipeline.pipeline_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_name", sa.String(length=200), nullable=False),
        sa.Column("step_type", sa.String(length=50), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *_timestamp_columns(),
        sa.UniqueConstraint("pipeline_id", "step_order", name="uq_pipeline_step_order"),
        sa.CheckConstraint("step_order >= 1", name="ck_pipeline_step_order_positive"),
    )

    op.create_table(
        "pipeline_run",
        sa.Column("run_id", sa.Integer(), primary_key=True),
        sa.Column(
            "pipeline_id",
            sa.Integer(),
            sa.ForeignKey("pipeline.pipeline_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("run_no", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", run_status, nullable=False),
        sa.Column("rows_processed", sa.Integer(), nullable=True),
        *_timestamp_columns(),
        sa.UniqueConstraint("pipeline_id", "run_no", name="uq_pipeline_run_pipeline_no"),
        sa.CheckConstraint("run_no >= 1", name="ck_pipeline_run_run_no_positive"),
        sa.CheckConstraint(
            "rows_processed IS NULL OR rows_processed >= 0",
            name="ck_pipeline_run_rows_nonneg",
        ),
        sa.CheckConstraint(
            "end_time IS NULL OR end_time >= start_time",
            name="ck_pipeline_run_time_order",
        ),
    )

    op.create_table(
        "uses_data",
        sa.Column(
            "pipeline_id",
            sa.Integer(),
            sa.ForeignKey("pipeline.pipeline_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "dataset_id",
            sa.Integer(),
            sa.ForeignKey("dataset.dataset_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("data_role", data_role, primary_key=True),
        *_timestamp_columns(),
    )
    op.create_index("ix_uses_data_dataset_id", "uses_data", ["dataset_id"])

    op.create_table(
        "dataset_dependency",
        sa.Column(
            "upstream_dataset_id",
            sa.Integer(),
            sa.ForeignKey("dataset.dataset_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "downstream_dataset_id",
            sa.Integer(),
            sa.ForeignKey("dataset.dataset_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        *_timestamp_columns(),
        sa.CheckConstraint(
            "upstream_dataset_id <> downstream_dataset_id",
            name="ck_dataset_dependency_no_self",
        ),
    )
    op.create_index(
        "ix_dataset_dependency_downstream",
        "dataset_dependency",
        ["downstream_dataset_id"],
    )

    op.create_table(
        "quality_check",
        sa.Column("check_id", sa.Integer(), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.Integer(),
            sa.ForeignKey("dataset.dataset_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("check_type", sa.String(length=50), nullable=False),
        sa.Column("severity", severity, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *_timestamp_columns(),
        sa.UniqueConstraint("dataset_id", "name", name="uq_quality_check_dataset_name"),
    )

    op.create_table(
        "check_result",
        sa.Column("result_id", sa.Integer(), primary_key=True),
        sa.Column(
            "check_id",
            sa.Integer(),
            sa.ForeignKey("quality_check.check_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("pipeline_run.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", check_result_status, nullable=False),
        sa.Column("failed_rows", sa.Integer(), nullable=True),
        sa.Column("observed_value", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamp_columns(),
        sa.UniqueConstraint("check_id", "run_id", name="uq_check_result_check_run"),
        sa.CheckConstraint(
            "failed_rows IS NULL OR failed_rows >= 0",
            name="ck_check_result_failed_rows_nonneg",
        ),
    )
    op.create_index("ix_check_result_run_id", "check_result", ["run_id"])

    op.create_table(
        "incident",
        sa.Column("incident_id", sa.Integer(), primary_key=True),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("pipeline_run.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("incident_type", sa.String(length=50), nullable=False),
        sa.Column("severity", severity, nullable=False),
        sa.Column("status", incident_status, nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        *_timestamp_columns(),
        sa.CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= opened_at",
            name="ck_incident_resolved_after_opened",
        ),
        sa.CheckConstraint(
            "status <> 'RESOLVED' OR resolved_at IS NOT NULL",
            name="ck_incident_resolved_requires_time",
        ),
    )
    op.create_index("ix_incident_run_id", "incident", ["run_id"])


def downgrade() -> None:
    op.drop_index("ix_incident_run_id", table_name="incident")
    op.drop_table("incident")
    op.drop_index("ix_check_result_run_id", table_name="check_result")
    op.drop_table("check_result")
    op.drop_table("quality_check")
    op.drop_index("ix_dataset_dependency_downstream", table_name="dataset_dependency")
    op.drop_table("dataset_dependency")
    op.drop_index("ix_uses_data_dataset_id", table_name="uses_data")
    op.drop_table("uses_data")
    op.drop_table("pipeline_run")
    op.drop_table("pipeline_step")
    op.drop_index("ix_dataset_source_id", table_name="dataset")
    op.drop_table("dataset")
    op.drop_table("data_source")
    op.drop_table("pipeline")

    bind = op.get_bind()
    for enum_type in reversed(_ALL_ENUMS):
        enum_type.drop(bind, checkfirst=True)
