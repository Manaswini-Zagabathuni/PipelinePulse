"""Offline, deterministic tests for the Online Retail II validation/profiling.

These never download the real dataset: they use the small synthetic fixture
``data/fixtures/online_retail_sample.csv`` and direct function calls.
"""

from datetime import datetime
from pathlib import Path

import pytest
from scripts.register_online_retail import register_metadata
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from pipelinepulse.models import Dataset, DataSource, Pipeline, PipelineStep
from pipelinepulse.online_retail import (
    EXPECTED_COLUMNS,
    SourceValidationError,
    is_cancellation,
    parse_date,
    parse_float,
    parse_int,
    profile_rows,
    read_delimited_rows,
    validate_columns,
    validate_source_file,
)

FIXTURE = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "online_retail_sample.csv"


def test_fixture_exists_and_has_expected_header() -> None:
    assert FIXTURE.exists()
    header = FIXTURE.read_text(encoding="utf-8").splitlines()[0].split(",")
    assert header == EXPECTED_COLUMNS


# --- Column validation -------------------------------------------------------
def test_validate_columns_ok() -> None:
    validate_columns(EXPECTED_COLUMNS)


def test_validate_columns_missing_fails() -> None:
    with pytest.raises(SourceValidationError):
        validate_columns(["Invoice", "StockCode", "Quantity"])


def test_validate_columns_rejects_renamed_column() -> None:
    renamed = [c if c != "Customer ID" else "CustomerID" for c in EXPECTED_COLUMNS]
    with pytest.raises(SourceValidationError):
        validate_columns(renamed)


# --- Source-file validation --------------------------------------------------
def test_validate_source_file_missing(tmp_path: Path) -> None:
    with pytest.raises(SourceValidationError):
        validate_source_file(tmp_path / "does_not_exist.xlsx")


def test_validate_source_file_ok() -> None:
    validate_source_file(FIXTURE)


# --- Parsing -----------------------------------------------------------------
def test_parse_date() -> None:
    assert parse_date("2009-12-01 07:45:00") == datetime(2009, 12, 1, 7, 45)
    assert parse_date("") is None
    assert parse_date(None) is None
    existing = datetime(2010, 1, 1)
    assert parse_date(existing) is existing


def test_parse_quantity() -> None:
    assert parse_int("12") == 12
    assert parse_int("-12") == -12
    assert parse_int("0") == 0
    assert parse_int("") is None
    assert parse_int("abc") is None


def test_parse_unit_price() -> None:
    assert parse_float("6.95") == 6.95
    assert parse_float("0.00") == 0.0
    assert parse_float("") is None
    assert parse_float("n/a") is None


def test_cancellation_detection() -> None:
    assert is_cancellation("C489449") is True
    assert is_cancellation("c489449") is True
    assert is_cancellation("489434") is False
    assert is_cancellation(None) is False


# --- Profiler calculations ---------------------------------------------------
def test_profile_rows_on_fixture() -> None:
    result = profile_rows(read_delimited_rows(FIXTURE))
    assert result.total_rows == 8
    assert result.cancellation_rows == 1
    assert result.missing_customer_id == 1
    assert result.missing_by_column["Customer ID"] == 1
    assert result.non_positive_quantity == 2  # the cancellation (-12) and the 0-qty row
    assert result.non_positive_price == 1
    assert result.duplicate_rows == 1
    assert result.unique_countries == 3
    assert result.date_min == datetime(2009, 12, 1, 7, 45)
    assert result.date_max == datetime(2009, 12, 2, 12, 0)
    assert 0 < result.missing_customer_id_rate < 1


def test_profile_rows_empty() -> None:
    result = profile_rows([])
    assert result.total_rows == 0
    assert result.missing_customer_id_rate == 0.0


# --- Metadata registration (no transaction rows) -----------------------------
def test_register_metadata_is_idempotent(db_session: Session) -> None:
    ids = register_metadata(db_session)
    assert all(ids.values())

    ids_again = register_metadata(db_session)
    assert ids_again == ids

    assert (
        db_session.scalar(
            select(func.count())
            .select_from(DataSource)
            .where(DataSource.source_name == "UCI Online Retail II")
        )
        == 1
    )
    assert db_session.scalar(select(func.count()).select_from(Dataset)) == 1
    assert db_session.scalar(select(func.count()).select_from(Pipeline)) == 1
    assert db_session.scalar(select(func.count()).select_from(PipelineStep)) == 3
