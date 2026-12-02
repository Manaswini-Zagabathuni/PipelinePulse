"""Pipeline and PipelineRun models.

A ``Pipeline`` is a pipeline *definition*. A ``PipelineRun`` is a single
*execution* of that definition. The academic model treats the run as a weak
entity keyed by (pipeline, run_no); here the run gets a surrogate ``run_id``
primary key, while the original business rule is preserved as
``UNIQUE(pipeline_id, run_no)``.
"""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..enums import PIPELINE_STATUS_ENUM, RUN_STATUS_ENUM, PipelineStatus, RunStatus
from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .incident import Incident
    from .quality import CheckResult


class Pipeline(TimestampMixin, Base):
    __tablename__ = "pipeline"

    pipeline_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[PipelineStatus] = mapped_column(
        PIPELINE_STATUS_ENUM, nullable=False, default=PipelineStatus.ACTIVE
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    runs: Mapped[List["PipelineRun"]] = relationship(
        back_populates="pipeline", cascade="all, delete-orphan"
    )
    steps: Mapped[List["PipelineStep"]] = relationship(
        back_populates="pipeline", cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("name", name="uq_pipeline_name"),)


class PipelineStep(TimestampMixin, Base):
    __tablename__ = "pipeline_step"

    step_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline.pipeline_id", ondelete="CASCADE"), nullable=False
    )
    step_name: Mapped[str] = mapped_column(String(200), nullable=False)
    step_type: Mapped[str] = mapped_column(String(50), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    pipeline: Mapped["Pipeline"] = relationship(back_populates="steps")

    __table_args__ = (
        # Step order must be unique within a pipeline so two steps cannot claim
        # the same position.
        UniqueConstraint("pipeline_id", "step_order", name="uq_pipeline_step_order"),
        CheckConstraint("step_order >= 1", name="ck_pipeline_step_order_positive"),
    )


class PipelineRun(TimestampMixin, Base):
    __tablename__ = "pipeline_run"

    run_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline.pipeline_id", ondelete="CASCADE"), nullable=False
    )
    run_no: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[RunStatus] = mapped_column(
        RUN_STATUS_ENUM, nullable=False, default=RunStatus.RUNNING
    )
    rows_processed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    pipeline: Mapped["Pipeline"] = relationship(back_populates="runs")
    check_results: Mapped[List["CheckResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    incidents: Mapped[List["Incident"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("pipeline_id", "run_no", name="uq_pipeline_run_pipeline_no"),
        CheckConstraint("run_no >= 1", name="ck_pipeline_run_run_no_positive"),
        CheckConstraint(
            "rows_processed IS NULL OR rows_processed >= 0",
            name="ck_pipeline_run_rows_nonneg",
        ),
        CheckConstraint(
            "end_time IS NULL OR end_time >= start_time",
            name="ck_pipeline_run_time_order",
        ),
    )
