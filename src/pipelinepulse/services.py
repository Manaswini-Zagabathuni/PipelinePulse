"""Query/service functions.

Thin, explicit read queries over the ORM. Kept as plain functions (no
repository/service classes) to match the project's scale. Routers call these and
map the results into Pydantic schemas; services never build HTTP responses.
"""

from collections.abc import Sequence
from typing import Optional

from sqlalchemy import Row, and_, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .enums import CheckResultStatus, IncidentStatus, RunStatus, Severity
from .models import (
    CheckResult,
    Dataset,
    DataSource,
    Incident,
    Pipeline,
    PipelineRun,
    PipelineStep,
    QualityCheck,
    UsesData,
)


def _count(db: Session, model, conditions: list) -> int:
    stmt = select(func.count()).select_from(model)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    return db.scalar(stmt) or 0


def _list(db: Session, model, conditions: list, order_by: list, limit: int, offset: int):
    total = _count(db, model, conditions)
    stmt = select(model)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    stmt = stmt.order_by(*order_by).limit(limit).offset(offset)
    return list(db.scalars(stmt).all()), total


# --- DataSource --------------------------------------------------------------
def list_data_sources(db: Session, limit: int, offset: int):
    return _list(db, DataSource, [], [DataSource.source_id], limit, offset)


def get_data_source(db: Session, source_id: int) -> Optional[DataSource]:
    return db.get(DataSource, source_id)


# --- Dataset -----------------------------------------------------------------
def list_datasets(db: Session, limit: int, offset: int, source_id: Optional[int] = None):
    conditions = []
    if source_id is not None:
        conditions.append(Dataset.source_id == source_id)
    return _list(db, Dataset, conditions, [Dataset.dataset_id], limit, offset)


def get_dataset(db: Session, dataset_id: int) -> Optional[Dataset]:
    stmt = (
        select(Dataset).options(joinedload(Dataset.source)).where(Dataset.dataset_id == dataset_id)
    )
    return db.scalars(stmt).first()


# --- Pipeline ----------------------------------------------------------------
def list_pipelines(db: Session, limit: int, offset: int):
    return _list(db, Pipeline, [], [Pipeline.pipeline_id], limit, offset)


def get_pipeline(db: Session, pipeline_id: int) -> Optional[Pipeline]:
    stmt = (
        select(Pipeline)
        .options(selectinload(Pipeline.steps))
        .where(Pipeline.pipeline_id == pipeline_id)
    )
    return db.scalars(stmt).first()


def pipeline_exists(db: Session, pipeline_id: int) -> bool:
    return db.get(Pipeline, pipeline_id) is not None


def get_pipeline_dataset_links(db: Session, pipeline_id: int) -> Sequence[Row]:
    stmt = (
        select(UsesData.dataset_id, Dataset.name, UsesData.data_role)
        .join(Dataset, Dataset.dataset_id == UsesData.dataset_id)
        .where(UsesData.pipeline_id == pipeline_id)
        .order_by(UsesData.data_role, Dataset.name)
    )
    return db.execute(stmt).all()


def list_pipeline_steps(db: Session, pipeline_id: int) -> list[PipelineStep]:
    stmt = (
        select(PipelineStep)
        .where(PipelineStep.pipeline_id == pipeline_id)
        .order_by(PipelineStep.step_order)
    )
    return list(db.scalars(stmt).all())


# --- PipelineRun -------------------------------------------------------------
def list_pipeline_runs(
    db: Session,
    limit: int,
    offset: int,
    pipeline_id: Optional[int] = None,
    run_status: Optional[RunStatus] = None,
):
    conditions = []
    if pipeline_id is not None:
        conditions.append(PipelineRun.pipeline_id == pipeline_id)
    if run_status is not None:
        conditions.append(PipelineRun.status == run_status)
    # Newest first.
    order_by = [PipelineRun.start_time.desc(), PipelineRun.run_id.desc()]
    return _list(db, PipelineRun, conditions, order_by, limit, offset)


def get_pipeline_run(db: Session, run_id: int) -> Optional[PipelineRun]:
    return db.get(PipelineRun, run_id)


# --- QualityCheck ------------------------------------------------------------
def list_quality_checks(db: Session, limit: int, offset: int, dataset_id: Optional[int] = None):
    conditions = []
    if dataset_id is not None:
        conditions.append(QualityCheck.dataset_id == dataset_id)
    return _list(db, QualityCheck, conditions, [QualityCheck.check_id], limit, offset)


def get_quality_check(db: Session, check_id: int) -> Optional[QualityCheck]:
    return db.get(QualityCheck, check_id)


# --- CheckResult -------------------------------------------------------------
def list_check_results(
    db: Session,
    limit: int,
    offset: int,
    check_id: Optional[int] = None,
    run_id: Optional[int] = None,
    result_status: Optional[CheckResultStatus] = None,
):
    conditions = []
    if check_id is not None:
        conditions.append(CheckResult.check_id == check_id)
    if run_id is not None:
        conditions.append(CheckResult.run_id == run_id)
    if result_status is not None:
        conditions.append(CheckResult.status == result_status)
    return _list(db, CheckResult, conditions, [CheckResult.checked_at.desc()], limit, offset)


def get_check_result(db: Session, result_id: int) -> Optional[CheckResult]:
    return db.get(CheckResult, result_id)


# --- Incident ----------------------------------------------------------------
def list_incidents(
    db: Session,
    limit: int,
    offset: int,
    run_id: Optional[int] = None,
    severity: Optional[Severity] = None,
    status: Optional[IncidentStatus] = None,
):
    conditions = []
    if run_id is not None:
        conditions.append(Incident.run_id == run_id)
    if severity is not None:
        conditions.append(Incident.severity == severity)
    if status is not None:
        conditions.append(Incident.status == status)
    return _list(db, Incident, conditions, [Incident.opened_at.desc()], limit, offset)


def get_incident(db: Session, incident_id: int) -> Optional[Incident]:
    return db.get(Incident, incident_id)


# --- Health ------------------------------------------------------------------
def database_ready(db: Session) -> bool:
    db.execute(select(1))
    return True
