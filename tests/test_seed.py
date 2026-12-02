"""Seed-data integrity test (runs the deterministic seed on the SQLite fixture)."""

from __future__ import annotations

from scripts.seed import seed
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from pipelinepulse.enums import RunStatus
from pipelinepulse.models import (
    CheckResult,
    Dataset,
    DatasetDependency,
    DataSource,
    Incident,
    Pipeline,
    PipelineRun,
    PipelineStep,
    QualityCheck,
    UsesData,
)


def _count(session: Session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_seed_populates_coherent_scenario(db_session: Session) -> None:
    seed(db_session)

    assert _count(db_session, DataSource) >= 2
    assert _count(db_session, Dataset) >= 5
    assert _count(db_session, Pipeline) >= 2
    assert _count(db_session, PipelineStep) >= 4
    assert _count(db_session, PipelineRun) >= 2
    assert _count(db_session, UsesData) >= 2
    assert _count(db_session, DatasetDependency) >= 2
    assert _count(db_session, QualityCheck) >= 1
    assert _count(db_session, CheckResult) >= 2
    assert _count(db_session, Incident) >= 1

    succeeded = db_session.scalar(
        select(func.count())
        .select_from(PipelineRun)
        .where(PipelineRun.status == RunStatus.SUCCEEDED)
    )
    failed = db_session.scalar(
        select(func.count()).select_from(PipelineRun).where(PipelineRun.status == RunStatus.FAILED)
    )
    assert succeeded >= 1
    assert failed >= 1

    # Every dataset belongs to a source (FK NOT NULL).
    orphan = db_session.scalar(
        select(func.count()).select_from(Dataset).where(Dataset.source_id.is_(None))
    )
    assert orphan == 0

    # Seed is idempotent: re-running yields the same dataset count.
    before = _count(db_session, Dataset)
    seed(db_session)
    assert _count(db_session, Dataset) == before
