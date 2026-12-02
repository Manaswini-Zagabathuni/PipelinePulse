"""DataSource model.

A ``DataSource`` is the external origin of raw datasets (an API, a database, a
file feed, …). One source provides many datasets, and every dataset belongs to
exactly one source (``Dataset.source_id`` is NOT NULL). Deleting a source is
RESTRICTed while any dataset still references it, so provenance can never be
silently orphaned.
"""

from typing import TYPE_CHECKING, List

from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..enums import SOURCE_STATUS_ENUM, SourceStatus
from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .dataset import Dataset


class DataSource(TimestampMixin, Base):
    __tablename__ = "data_source"

    source_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source_location: Mapped[str] = mapped_column(String(500), nullable=False)
    source_status: Mapped[SourceStatus] = mapped_column(
        SOURCE_STATUS_ENUM, nullable=False, default=SourceStatus.ACTIVE
    )

    datasets: Mapped[List["Dataset"]] = relationship(back_populates="source")

    __table_args__ = (UniqueConstraint("source_name", name="uq_data_source_name"),)
