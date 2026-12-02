"""Database constraint tests (run against the SQLite fixture).

These verify the integrity rules that the schema is responsible for: unique
constraints, non-negative checks, self-dependency prevention, the INPUT/OUTPUT
rule, one-result-per-check-per-run, foreign keys, and the incident resolution
rule.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pipelinepulse.enums import (
    CheckResultStatus,
    DataRole,
    IncidentStatus,
    RunStatus,
    Severity,
    SourceStatus,
)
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

UTC = timezone.utc
T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _pipeline(session: Session, name: str = "P") -> Pipeline:
    pipeline = Pipeline(name=name)
    session.add(pipeline)
    session.flush()
    return pipeline


def _data_source(session: Session, name: str = "S") -> DataSource:
    source = DataSource(
        source_name=name,
        source_type="API",
        source_location="/src/",
        source_status=SourceStatus.ACTIVE,
    )
    session.add(source)
    session.flush()
    return source


def _dataset(session: Session, name: str = "D", source: DataSource | None = None) -> Dataset:
    if source is None:
        source = _data_source(session, name=f"src_{name}")
    dataset = Dataset(
        name=name,
        data_format="CSV",
        storage_location="/data/",
        source_id=source.source_id,
    )
    session.add(dataset)
    session.flush()
    return dataset


def _run(session: Session, pipeline: Pipeline, run_no: int = 1) -> PipelineRun:
    run = PipelineRun(
        pipeline_id=pipeline.pipeline_id,
        run_no=run_no,
        start_time=T0,
        status=RunStatus.SUCCEEDED,
    )
    session.add(run)
    session.flush()
    return run


def _check(session: Session, dataset: Dataset, name: str = "chk") -> QualityCheck:
    check = QualityCheck(
        dataset_id=dataset.dataset_id,
        name=name,
        check_type="NOT_NULL",
        severity=Severity.LOW,
    )
    session.add(check)
    session.flush()
    return check


def test_pipeline_name_is_unique(db_session: Session) -> None:
    _pipeline(db_session, "dup")
    db_session.add(Pipeline(name="dup"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_run_no_unique_within_pipeline(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    _run(db_session, pipeline, run_no=1)
    db_session.add(
        PipelineRun(
            pipeline_id=pipeline.pipeline_id,
            run_no=1,
            start_time=T0,
            status=RunStatus.RUNNING,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_same_run_no_allowed_across_pipelines(db_session: Session) -> None:
    p1 = _pipeline(db_session, "p1")
    p2 = _pipeline(db_session, "p2")
    _run(db_session, p1, run_no=1)
    _run(db_session, p2, run_no=1)  # must not raise


def test_dataset_self_dependency_rejected(db_session: Session) -> None:
    dataset = _dataset(db_session, "d1")
    db_session.add(
        DatasetDependency(
            upstream_dataset_id=dataset.dataset_id,
            downstream_dataset_id=dataset.dataset_id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_rows_processed_non_negative(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    db_session.add(
        PipelineRun(
            pipeline_id=pipeline.pipeline_id,
            run_no=1,
            start_time=T0,
            status=RunStatus.RUNNING,
            rows_processed=-1,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_run_end_after_start(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    db_session.add(
        PipelineRun(
            pipeline_id=pipeline.pipeline_id,
            run_no=1,
            start_time=T0,
            end_time=T0 - timedelta(hours=1),
            status=RunStatus.SUCCEEDED,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_uses_data_same_dataset_both_roles_allowed(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    dataset = _dataset(db_session, "d1")
    db_session.add(
        UsesData(
            pipeline_id=pipeline.pipeline_id,
            dataset_id=dataset.dataset_id,
            data_role=DataRole.INPUT,
        )
    )
    db_session.add(
        UsesData(
            pipeline_id=pipeline.pipeline_id,
            dataset_id=dataset.dataset_id,
            data_role=DataRole.OUTPUT,
        )
    )
    db_session.flush()  # must not raise


def test_uses_data_duplicate_role_rejected(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    dataset = _dataset(db_session, "d1")
    db_session.add(
        UsesData(
            pipeline_id=pipeline.pipeline_id,
            dataset_id=dataset.dataset_id,
            data_role=DataRole.INPUT,
        )
    )
    db_session.flush()
    db_session.add(
        UsesData(
            pipeline_id=pipeline.pipeline_id,
            dataset_id=dataset.dataset_id,
            data_role=DataRole.INPUT,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_failed_rows_non_negative(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    dataset = _dataset(db_session, "d1")
    run = _run(db_session, pipeline)
    check = _check(db_session, dataset)
    db_session.add(
        CheckResult(
            check_id=check.check_id,
            run_id=run.run_id,
            status=CheckResultStatus.FAIL,
            failed_rows=-5,
            checked_at=T0,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_one_check_result_per_check_per_run(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    dataset = _dataset(db_session, "d1")
    run = _run(db_session, pipeline)
    check = _check(db_session, dataset)
    db_session.add(
        CheckResult(
            check_id=check.check_id, run_id=run.run_id, status=CheckResultStatus.PASS, checked_at=T0
        )
    )
    db_session.flush()
    db_session.add(
        CheckResult(
            check_id=check.check_id, run_id=run.run_id, status=CheckResultStatus.WARN, checked_at=T0
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_foreign_key_enforced(db_session: Session) -> None:
    db_session.add(PipelineRun(pipeline_id=9999, run_no=1, start_time=T0, status=RunStatus.RUNNING))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_incident_resolved_requires_resolved_at(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    run = _run(db_session, pipeline)
    db_session.add(
        Incident(
            run_id=run.run_id,
            incident_type="X",
            severity=Severity.HIGH,
            status=IncidentStatus.RESOLVED,
            opened_at=T0,
            resolved_at=None,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_incident_resolved_with_time_allowed(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    run = _run(db_session, pipeline)
    db_session.add(
        Incident(
            run_id=run.run_id,
            incident_type="X",
            severity=Severity.HIGH,
            status=IncidentStatus.RESOLVED,
            opened_at=T0,
            resolved_at=T0 + timedelta(hours=1),
        )
    )
    db_session.flush()  # must not raise


def test_invalid_enum_value_rejected(db_session: Session) -> None:
    # Bypass the Python enum with a raw INSERT to prove the DB rejects it.
    with pytest.raises(IntegrityError):
        db_session.execute(text("INSERT INTO pipeline (name, status) VALUES ('bad', 'BOGUS')"))


def test_duplicate_dataset_dependency_rejected(db_session: Session) -> None:
    up = _dataset(db_session, "up")
    down = _dataset(db_session, "down")
    db_session.add(
        DatasetDependency(upstream_dataset_id=up.dataset_id, downstream_dataset_id=down.dataset_id)
    )
    db_session.flush()
    db_session.add(
        DatasetDependency(upstream_dataset_id=up.dataset_id, downstream_dataset_id=down.dataset_id)
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_quality_check_requires_valid_dataset(db_session: Session) -> None:
    db_session.add(
        QualityCheck(dataset_id=9999, name="c", check_type="NOT_NULL", severity=Severity.LOW)
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_check_result_requires_valid_quality_check(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    run = _run(db_session, pipeline)
    db_session.add(
        CheckResult(check_id=9999, run_id=run.run_id, status=CheckResultStatus.PASS, checked_at=T0)
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_check_result_requires_valid_run(db_session: Session) -> None:
    dataset = _dataset(db_session, "d1")
    check = _check(db_session, dataset)
    db_session.add(
        CheckResult(
            check_id=check.check_id, run_id=9999, status=CheckResultStatus.PASS, checked_at=T0
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_incident_requires_valid_run(db_session: Session) -> None:
    db_session.add(
        Incident(
            run_id=9999,
            incident_type="X",
            severity=Severity.HIGH,
            status=IncidentStatus.OPEN,
            opened_at=T0,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


# --- DataSource / Dataset ----------------------------------------------------


def test_dataset_requires_source(db_session: Session) -> None:
    db_session.add(Dataset(name="d", data_format="CSV", storage_location="/x/"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_dataset_source_fk_enforced(db_session: Session) -> None:
    db_session.add(Dataset(name="d", data_format="CSV", storage_location="/x/", source_id=9999))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_data_source_provides_many_datasets(db_session: Session) -> None:
    source = _data_source(db_session, "shared")
    _dataset(db_session, "d1", source=source)
    _dataset(db_session, "d2", source=source)
    db_session.refresh(source)
    assert {d.name for d in source.datasets} == {"d1", "d2"}


def test_data_source_name_unique(db_session: Session) -> None:
    _data_source(db_session, "dup")
    db_session.add(DataSource(source_name="dup", source_type="API", source_location="/x/"))
    with pytest.raises(IntegrityError):
        db_session.flush()


# --- Pipeline / PipelineStep -------------------------------------------------


def _step(session: Session, pipeline: Pipeline, order: int, name: str = "s") -> PipelineStep:
    step = PipelineStep(
        pipeline_id=pipeline.pipeline_id, step_name=name, step_type="EXTRACT", step_order=order
    )
    session.add(step)
    session.flush()
    return step


def test_pipeline_step_requires_pipeline(db_session: Session) -> None:
    db_session.add(PipelineStep(pipeline_id=9999, step_name="s", step_type="EXTRACT", step_order=1))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_pipeline_step_order_unique_within_pipeline(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    _step(db_session, pipeline, order=1, name="a")
    db_session.add(
        PipelineStep(
            pipeline_id=pipeline.pipeline_id, step_name="b", step_type="LOAD", step_order=1
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_pipeline_step_order_allowed_across_pipelines(db_session: Session) -> None:
    p1 = _pipeline(db_session, "p1")
    p2 = _pipeline(db_session, "p2")
    _step(db_session, p1, order=1)
    _step(db_session, p2, order=1)  # same order, different pipeline -> allowed


def test_pipeline_step_order_positive(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    db_session.add(
        PipelineStep(
            pipeline_id=pipeline.pipeline_id, step_name="s", step_type="EXTRACT", step_order=0
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_pipeline_has_ordered_steps(db_session: Session) -> None:
    pipeline = _pipeline(db_session, "p1")
    _step(db_session, pipeline, order=1, name="extract")
    _step(db_session, pipeline, order=2, name="load")
    db_session.refresh(pipeline)
    assert len(pipeline.steps) == 2
