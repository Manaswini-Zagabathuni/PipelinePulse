"""Shared pytest fixtures.

The test suite runs against an in-memory SQLite database so it executes without a
running PostgreSQL. SQLAlchemy renders the native-enum columns as ``VARCHAR`` +
``CHECK`` on SQLite, and foreign keys are enabled via PRAGMA, so unique, check,
and foreign-key constraints are all exercised. (Native PostgreSQL enum types and
the Alembic migration are verified separately against Postgres.)
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from scripts.seed import seed
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from pipelinepulse.db import get_db
from pipelinepulse.main import app
from pipelinepulse.models import Base


@pytest.fixture()
def engine() -> Iterator[Engine]:
    eng = create_engine(
        "sqlite+pysqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(eng, "connect")
    def _enable_sqlite_fks(dbapi_connection, _record):  # pragma: no cover - trivial
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(eng)
    try:
        yield eng
    finally:
        Base.metadata.drop_all(eng)
        eng.dispose()


@pytest.fixture()
def db_session(engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with factory() as session:
        yield session


@pytest.fixture()
def api_client(engine: Engine) -> Iterator[TestClient]:
    """A TestClient backed by a seeded in-memory database.

    The app's ``get_db`` dependency is overridden to use the test engine, and the
    deterministic seed is loaded so endpoints return real demo records.
    """
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with factory() as seed_session:
        seed(seed_session)

    def override_get_db() -> Iterator[Session]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
