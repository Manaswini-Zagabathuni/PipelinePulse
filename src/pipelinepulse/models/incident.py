"""Incident model.

For the MVP every incident belongs to exactly one pipeline run; a run may have
zero or more incidents. ``resolution_time`` is intentionally *not* stored and is
derived from ``resolved_at - opened_at`` when needed.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..enums import (
    INCIDENT_STATUS_ENUM,
    SEVERITY_ENUM,
    IncidentStatus,
    Severity,
)
from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .pipeline import PipelineRun


class Incident(TimestampMixin, Base):
    __tablename__ = "incident"

    incident_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_run.run_id", ondelete="CASCADE"), nullable=False
    )
    incident_type: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[Severity] = mapped_column(
        SEVERITY_ENUM, nullable=False, default=Severity.MEDIUM
    )
    status: Mapped[IncidentStatus] = mapped_column(
        INCIDENT_STATUS_ENUM, nullable=False, default=IncidentStatus.OPEN
    )
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    run: Mapped["PipelineRun"] = relationship(back_populates="incidents")

    __table_args__ = (
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= opened_at",
            name="ck_incident_resolved_after_opened",
        ),
        CheckConstraint(
            "status <> 'RESOLVED' OR resolved_at IS NOT NULL",
            name="ck_incident_resolved_requires_time",
        ),
        Index("ix_incident_run_id", "run_id"),
    )
