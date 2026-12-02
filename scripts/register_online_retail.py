"""Register UCI Online Retail II in the PipelinePulse *metadata* database.

This records a DataSource, a Dataset, and an ingestion Pipeline with steps that
*describe* the external asset. It never stores transaction rows, and it does not
record PipelineRun / CheckResult execution results (no real ingestion runs here).
The operation is idempotent (keyed by the unique names).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from pipelinepulse.db import SessionLocal
from pipelinepulse.enums import PipelineStatus, SourceStatus
from pipelinepulse.logging_config import configure_logging
from pipelinepulse.models import Dataset, DataSource, Pipeline, PipelineStep
from pipelinepulse.online_retail import ARCHIVE_FILENAME, OFFICIAL_URL

SOURCE_NAME = "UCI Online Retail II"
DATASET_NAME = "raw_online_retail"
PIPELINE_NAME = "Online Retail Ingestion"
STORAGE_LOCATION = f"data/raw/{ARCHIVE_FILENAME}"
STEP_NAMES = ["Extract", "Validate Source", "Profile"]


def register_metadata(session: Session) -> dict[str, int]:
    """Create (or reuse) the Online Retail II metadata records. Idempotent."""
    source = session.scalar(select(DataSource).where(DataSource.source_name == SOURCE_NAME))
    if source is None:
        source = DataSource(
            source_name=SOURCE_NAME,
            source_type="FILE_FEED",
            source_location=OFFICIAL_URL,
            source_status=SourceStatus.ACTIVE,
        )
        session.add(source)
        session.flush()

    dataset = session.scalar(select(Dataset).where(Dataset.name == DATASET_NAME))
    if dataset is None:
        dataset = Dataset(
            name=DATASET_NAME,
            data_format="XLSX",
            storage_location=STORAGE_LOCATION,
            source_id=source.source_id,
        )
        session.add(dataset)
        session.flush()

    pipeline = session.scalar(select(Pipeline).where(Pipeline.name == PIPELINE_NAME))
    if pipeline is None:
        pipeline = Pipeline(
            name=PIPELINE_NAME,
            status=PipelineStatus.ACTIVE,
            description="Extract, validate, and profile the UCI Online Retail II source.",
        )
        session.add(pipeline)
        session.flush()
        for order, step_name in enumerate(STEP_NAMES, start=1):
            session.add(
                PipelineStep(
                    pipeline_id=pipeline.pipeline_id,
                    step_name=step_name,
                    step_type="INGEST",
                    step_order=order,
                )
            )

    session.commit()
    return {
        "source_id": source.source_id,
        "dataset_id": dataset.dataset_id,
        "pipeline_id": pipeline.pipeline_id,
    }


def main() -> None:
    configure_logging()
    with SessionLocal() as session:
        ids = register_metadata(session)
    print("Registered Online Retail II metadata:", ids)


if __name__ == "__main__":
    main()
