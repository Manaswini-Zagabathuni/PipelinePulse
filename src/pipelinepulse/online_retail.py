"""UCI Online Retail II: source constants, validation, and read-only profiling.

This module is intentionally pure (no database imports): it validates and
profiles the *business* data. The actual transaction rows are never loaded into
the PipelinePulse metadata database — that is handled separately. Metadata
registration lives in ``scripts/register_online_retail.py``.

Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii (UCI, CC BY 4.0).
The official page documents idealized column names (InvoiceNo, UnitPrice,
CustomerID); the distributed .xlsx uses the headers in ``EXPECTED_COLUMNS``.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# --- Source facts (verified against the official UCI page) -------------------
OFFICIAL_URL = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
DOI = "https://doi.org/10.24432/C5CG6D"
LICENSE = "Creative Commons Attribution 4.0 International (CC BY 4.0)"
CITATION = (
    "Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. "
    "https://doi.org/10.24432/C5CG6D"
)
ARCHIVE_FILENAME = "online_retail_II.xlsx"
# Actual headers in the distributed workbook (both sheets share them).
EXPECTED_COLUMNS = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
]


class SourceValidationError(Exception):
    """Raised when the source file or structure does not match expectations."""


# --- Validation --------------------------------------------------------------
def validate_columns(header: Sequence[str]) -> None:
    """Ensure every required column is present and not silently renamed."""
    present = {str(h).strip() for h in header if h is not None}
    missing = [c for c in EXPECTED_COLUMNS if c not in present]
    if missing:
        raise SourceValidationError(
            f"source is missing required columns {missing}; found {sorted(present)}"
        )


def validate_source_file(path: Path) -> None:
    """Ensure the expected source file exists on disk."""
    if not path.exists():
        raise SourceValidationError(f"source file not found: {path}")
    if not path.is_file():
        raise SourceValidationError(f"source path is not a file: {path}")


# --- Parsing helpers ---------------------------------------------------------
_DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d")


def parse_date(value: object) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def parse_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))  # type: ignore[arg-type]  # tolerate "12" and "12.0"
    except (TypeError, ValueError):
        return None


def parse_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def is_cancellation(invoice: object) -> bool:
    """Documented semantics: an invoice code starting with 'c' is a cancellation."""
    if invoice is None:
        return False
    return str(invoice).strip().upper().startswith("C")


def is_missing(value: object) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


# --- Profiling ---------------------------------------------------------------
@dataclass
class ProfileResult:
    total_rows: int = 0
    columns: list[str] = field(default_factory=lambda: list(EXPECTED_COLUMNS))
    missing_by_column: dict[str, int] = field(default_factory=dict)
    duplicate_rows: int = 0
    date_min: datetime | None = None
    date_max: datetime | None = None
    unique_countries: int = 0
    missing_customer_id: int = 0
    non_positive_quantity: int = 0
    non_positive_price: int = 0
    cancellation_rows: int = 0

    @property
    def missing_customer_id_rate(self) -> float:
        return self.missing_customer_id / self.total_rows if self.total_rows else 0.0

    @property
    def cancellation_rate(self) -> float:
        return self.cancellation_rows / self.total_rows if self.total_rows else 0.0

    def to_dict(self) -> dict:
        return {
            "total_rows": self.total_rows,
            "columns": self.columns,
            "missing_by_column": self.missing_by_column,
            "duplicate_rows": self.duplicate_rows,
            "date_min": self.date_min.isoformat() if self.date_min else None,
            "date_max": self.date_max.isoformat() if self.date_max else None,
            "unique_countries": self.unique_countries,
            "missing_customer_id": self.missing_customer_id,
            "missing_customer_id_rate": round(self.missing_customer_id_rate, 6),
            "non_positive_quantity": self.non_positive_quantity,
            "non_positive_price": self.non_positive_price,
            "cancellation_rows": self.cancellation_rows,
            "cancellation_rate": round(self.cancellation_rate, 6),
        }


def _normalize(value: object) -> str:
    return str(value).strip() if value is not None else ""


def profile_rows(rows: Iterable[Mapping[str, object]]) -> ProfileResult:
    """Compute read-only quality metrics over an iterable of row mappings.

    Pure and streaming: never mutates the source. Duplicate detection hashes the
    normalized tuple of all expected columns.
    """
    result = ProfileResult()
    missing = {c: 0 for c in EXPECTED_COLUMNS}
    countries: set[str] = set()
    seen: set[tuple] = set()

    for row in rows:
        result.total_rows += 1

        for column in EXPECTED_COLUMNS:
            if is_missing(row.get(column)):
                missing[column] += 1

        key = tuple(_normalize(row.get(column)) for column in EXPECTED_COLUMNS)
        if key in seen:
            result.duplicate_rows += 1
        else:
            seen.add(key)

        parsed_date = parse_date(row.get("InvoiceDate"))
        if parsed_date is not None:
            if result.date_min is None or parsed_date < result.date_min:
                result.date_min = parsed_date
            if result.date_max is None or parsed_date > result.date_max:
                result.date_max = parsed_date

        country = row.get("Country")
        if not is_missing(country):
            countries.add(str(country).strip())

        if is_missing(row.get("Customer ID")):
            result.missing_customer_id += 1

        quantity = parse_int(row.get("Quantity"))
        if quantity is not None and quantity <= 0:
            result.non_positive_quantity += 1

        price = parse_float(row.get("Price"))
        if price is not None and price <= 0:
            result.non_positive_price += 1

        if is_cancellation(row.get("Invoice")):
            result.cancellation_rows += 1

    result.missing_by_column = missing
    result.unique_countries = len(countries)
    return result


# --- Loaders -----------------------------------------------------------------
def read_delimited_rows(path: Path) -> list[dict[str, str]]:
    """Read a CSV/TSV source (used by the deterministic test fixture)."""
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        validate_columns(reader.fieldnames or [])
        return [dict(row) for row in reader]


def xlsx_sheet_names(path: Path) -> list[str]:
    import openpyxl  # imported lazily; part of the optional 'data' extra

    workbook = openpyxl.load_workbook(path, read_only=True)
    try:
        return list(workbook.sheetnames)
    finally:
        workbook.close()


def iter_xlsx_rows(path: Path) -> Iterable[dict[str, object]]:
    """Stream rows from every sheet of the workbook, validating each header."""
    try:
        import openpyxl
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise SourceValidationError(
            "openpyxl is required to read .xlsx files; install the 'data' extra: "
            'pip install -e ".[data]"'
        ) from exc

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if not workbook.sheetnames:
            raise SourceValidationError("workbook contains no sheets")
        for sheet_name in workbook.sheetnames:
            worksheet = workbook[sheet_name]
            rows = worksheet.iter_rows(values_only=True)
            try:
                header_raw = next(rows)
            except StopIteration:
                continue
            header = [str(c).strip() if c is not None else "" for c in header_raw]
            validate_columns(header)
            index = {column: header.index(column) for column in EXPECTED_COLUMNS}
            for raw in rows:
                if all(value is None for value in raw):
                    continue
                yield {column: raw[index[column]] for column in EXPECTED_COLUMNS}
    finally:
        workbook.close()


def profile_xlsx(path: Path) -> ProfileResult:
    validate_source_file(path)
    return profile_rows(iter_xlsx_rows(path))
