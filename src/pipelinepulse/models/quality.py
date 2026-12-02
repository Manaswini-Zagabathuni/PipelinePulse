"""QualityCheck and CheckResult models.

A ``QualityCheck`` is a rule bound to exactly one dataset. A ``CheckResult`` is
the outcome of running one check during one pipeline run, so it carries foreign
keys to both ``quality_check`` and ``pipeline_run``. The result reaches its
dataset through ``CheckResult -> QualityCheck -> Dataset`` (dataset_id is
intentionally *not* duplicated onto ``check_result``).
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..enums import (
    CHECK_RESULT_STATUS_ENUM,
    SEVERITY_ENUM,
    CheckResultStatus,
    Severity,
)
from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .dataset import Dataset
    from .pipeline import PipelineRun


class QualityCheck(TimestampMixin, Base):
    __tablename__ = "quality_check"

    check_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("dataset.dataset_id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    check_type: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[Severity] = mapped_column(
        SEVERITY_ENUM, nullable=False, default=Severity.MEDIUM
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    dataset: Mapped["Dataset"] = relationship(back_populates="quality_checks")
    results: Mapped[List["CheckResult"]] = relationship(
        back_populates="check", cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("dataset_id", "name", name="uq_quality_check_dataset_name"),)


class CheckResult(TimestampMixin, Base):
    __tablename__ = "check_result"

    result_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    check_id: Mapped[int] = mapped_column(
        ForeignKey("quality_check.check_id", ondelete="CASCADE"), nullable=False
    )
    run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_run.run_id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[CheckResultStatus] = mapped_column(CHECK_RESULT_STATUS_ENUM, nullable=False)
    failed_rows: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    observed_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 4), nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    check: Mapped["QualityCheck"] = relationship(back_populates="results")
    run: Mapped["PipelineRun"] = relationship(back_populates="check_results")

    __table_args__ = (
        # One result per check per run (MVP rule). Doubles as the index for
        # per-check history lookups via the leftmost column.
        UniqueConstraint("check_id", "run_id", name="uq_check_result_check_run"),
        CheckConstraint(
            "failed_rows IS NULL OR failed_rows >= 0",
            name="ck_check_result_failed_rows_nonneg",
        ),
        Index("ix_check_result_run_id", "run_id"),
    )
