"""Dataset, UsesData, and DatasetDependency models.

``UsesData`` resolves the many-to-many between pipelines and datasets. Its
primary key is (pipeline_id, dataset_id, data_role) so the *same* dataset may be
both an INPUT and an OUTPUT of the same pipeline, but never duplicated for one
role.

``DatasetDependency`` is the recursive dataset-lineage edge
(upstream -> downstream). A CHECK constraint forbids direct self-dependency;
cycle protection across multiple edges is handled in the service/traversal layer
(future phase), not with database triggers.
"""

from typing import TYPE_CHECKING, List

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..enums import DATA_ROLE_ENUM, DataRole
from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .datasource import DataSource
    from .pipeline import Pipeline


class Dataset(TimestampMixin, Base):
    __tablename__ = "dataset"

    dataset_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    data_format: Mapped[str] = mapped_column(String(50), nullable=False)
    storage_location: Mapped[str] = mapped_column(String(500), nullable=False)
    # Every dataset belongs to exactly one source. RESTRICT prevents deleting a
    # source that still has datasets, so provenance is never orphaned.
    source_id: Mapped[int] = mapped_column(
        ForeignKey("data_source.source_id", ondelete="RESTRICT"), nullable=False
    )

    source: Mapped["DataSource"] = relationship(back_populates="datasets")
    quality_checks: Mapped[List["QualityCheck"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("name", name="uq_dataset_name"),
        Index("ix_dataset_source_id", "source_id"),
    )


class UsesData(TimestampMixin, Base):
    __tablename__ = "uses_data"

    pipeline_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline.pipeline_id", ondelete="CASCADE"), primary_key=True
    )
    dataset_id: Mapped[int] = mapped_column(
        ForeignKey("dataset.dataset_id", ondelete="CASCADE"), primary_key=True
    )
    data_role: Mapped[DataRole] = mapped_column(DATA_ROLE_ENUM, primary_key=True)

    pipeline: Mapped["Pipeline"] = relationship()
    dataset: Mapped["Dataset"] = relationship()

    __table_args__ = (
        # The composite PK already indexes by (pipeline_id, ...); add an index on
        # dataset_id for "which pipelines use dataset X" lookups.
        Index("ix_uses_data_dataset_id", "dataset_id"),
    )


class DatasetDependency(TimestampMixin, Base):
    __tablename__ = "dataset_dependency"

    upstream_dataset_id: Mapped[int] = mapped_column(
        ForeignKey("dataset.dataset_id", ondelete="CASCADE"), primary_key=True
    )
    downstream_dataset_id: Mapped[int] = mapped_column(
        ForeignKey("dataset.dataset_id", ondelete="CASCADE"), primary_key=True
    )

    upstream: Mapped["Dataset"] = relationship(foreign_keys=[upstream_dataset_id])
    downstream: Mapped["Dataset"] = relationship(foreign_keys=[downstream_dataset_id])

    __table_args__ = (
        CheckConstraint(
            "upstream_dataset_id <> downstream_dataset_id",
            name="ck_dataset_dependency_no_self",
        ),
        # The composite PK indexes by upstream first; add an index on downstream
        # for reverse traversal ("what feeds dataset X").
        Index("ix_dataset_dependency_downstream", "downstream_dataset_id"),
    )


# Imported so a standalone `import ...models.dataset` still registers QualityCheck
# for relationship resolution.
from .quality import QualityCheck  # noqa: E402,F401
