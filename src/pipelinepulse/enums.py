"""Controlled-value definitions and their SQLAlchemy enum types.

Each controlled value is a Python ``str`` enum (so values are readable and
JSON-serializable) paired with a single shared SQLAlchemy ``Enum`` instance.
On PostgreSQL these map to **native enum types**; on other backends (e.g. the
SQLite test fallback) SQLAlchemy renders them as ``VARCHAR`` + ``CHECK``.

Each SQLAlchemy enum type is instantiated exactly once and reused across models
so that a type shared by multiple tables (``severity``) is created only once.
"""

from __future__ import annotations

import enum

from sqlalchemy import Enum as SAEnum


class PipelineStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    DISABLED = "DISABLED"


class RunStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class CheckResultStatus(str, enum.Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARN = "WARN"


class Severity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class IncidentStatus(str, enum.Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"


class DataRole(str, enum.Enum):
    INPUT = "INPUT"
    OUTPUT = "OUTPUT"


class SourceStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    DEPRECATED = "DEPRECATED"


def _sa_enum(py_enum: type[enum.Enum], name: str) -> SAEnum:
    # values_callable stores the enum *value* (not its member name) as the
    # database label, keeping DB labels identical to the Python values.
    # create_constraint=True makes the non-native rendering (e.g. SQLite) emit a
    # CHECK (col IN (...)) so controlled values are enforced on every backend,
    # not only on PostgreSQL's native enum type. It is a no-op for native enums.
    return SAEnum(
        py_enum,
        name=name,
        values_callable=lambda e: [m.value for m in e],
        create_constraint=True,
    )


PIPELINE_STATUS_ENUM = _sa_enum(PipelineStatus, "pipeline_status")
RUN_STATUS_ENUM = _sa_enum(RunStatus, "run_status")
CHECK_RESULT_STATUS_ENUM = _sa_enum(CheckResultStatus, "check_result_status")
SEVERITY_ENUM = _sa_enum(Severity, "severity")
INCIDENT_STATUS_ENUM = _sa_enum(IncidentStatus, "incident_status")
DATA_ROLE_ENUM = _sa_enum(DataRole, "data_role")
SOURCE_STATUS_ENUM = _sa_enum(SourceStatus, "source_status")
