"""Pydantic response schemas (the API's public contract).

These are intentionally separate from the SQLAlchemy ORM models: endpoints never
expose ORM objects directly. ``from_attributes=True`` lets a schema be built
straight from an ORM instance. Detail schemas embed small *summary* schemas (no
back-references) to avoid circular or oversized nested responses.

``Optional[...]`` is used rather than ``X | None`` because Pydantic evaluates
these annotations at runtime and the project targets Python 3.9.
"""

from datetime import datetime
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, computed_field

from .enums import (
    CheckResultStatus,
    DataRole,
    IncidentStatus,
    PipelineStatus,
    RunStatus,
    Severity,
    SourceStatus,
)

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    """A simple limit/offset page of results."""

    items: list[T]
    total: int
    limit: int
    offset: int


# --- DataSource --------------------------------------------------------------
class DataSourceRead(ORMModel):
    source_id: int
    source_name: str
    source_type: str
    source_location: str
    source_status: SourceStatus
    created_at: datetime
    updated_at: datetime


class DataSourceSummary(ORMModel):
    source_id: int
    source_name: str
    source_type: str
    source_status: SourceStatus


# --- Dataset -----------------------------------------------------------------
class DatasetRead(ORMModel):
    dataset_id: int
    name: str
    data_format: str
    storage_location: str
    source_id: int
    created_at: datetime
    updated_at: datetime


class DatasetDetail(DatasetRead):
    source: DataSourceSummary


# --- PipelineStep ------------------------------------------------------------
class PipelineStepRead(ORMModel):
    step_id: int
    pipeline_id: int
    step_name: str
    step_type: str
    step_order: int
    description: Optional[str] = None


# --- Pipeline ----------------------------------------------------------------
class PipelineRead(ORMModel):
    pipeline_id: int
    name: str
    status: PipelineStatus
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PipelineDatasetLink(BaseModel):
    dataset_id: int
    name: str
    data_role: DataRole


class PipelineDetail(PipelineRead):
    steps: list[PipelineStepRead] = []
    datasets: list[PipelineDatasetLink] = []


# --- PipelineRun -------------------------------------------------------------
class PipelineRunRead(ORMModel):
    run_id: int
    pipeline_id: int
    run_no: int
    start_time: datetime
    end_time: Optional[datetime] = None
    status: RunStatus
    rows_processed: Optional[int] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def duration_seconds(self) -> Optional[float]:
        """Derived run duration (not stored)."""
        if self.end_time is None:
            return None
        return (self.end_time - self.start_time).total_seconds()


# --- QualityCheck ------------------------------------------------------------
class QualityCheckRead(ORMModel):
    check_id: int
    dataset_id: int
    name: str
    check_type: str
    severity: Severity
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- CheckResult -------------------------------------------------------------
class CheckResultRead(ORMModel):
    result_id: int
    check_id: int
    run_id: int
    status: CheckResultStatus
    failed_rows: Optional[int] = None
    observed_value: Optional[float] = None
    checked_at: datetime


# --- Incident ----------------------------------------------------------------
class IncidentRead(ORMModel):
    incident_id: int
    run_id: int
    incident_type: str
    severity: Severity
    status: IncidentStatus
    opened_at: datetime
    resolved_at: Optional[datetime] = None
    description: Optional[str] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolution_seconds(self) -> Optional[float]:
        """Derived incident resolution time (not stored)."""
        if self.resolved_at is None:
            return None
        return (self.resolved_at - self.opened_at).total_seconds()
