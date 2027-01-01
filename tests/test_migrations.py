"""Alembic migrations on a real PostgreSQL.

Skipped unless TEST_POSTGRES_URL is set (the CI sets it with a PostgreSQL service).
Checks that the migrations produce exactly the schema described by the models.

    TEST_POSTGRES_URL=postgresql+psycopg://user:pwd@localhost:5432/test pytest tests/test_migrations.py
"""

import os
from decimal import Decimal

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

from concordance import config
from concordance.db import Analysis, Base, new_session, reset_engine, save_analysis

from .data import SCENARIO, run_chain, seed_summary

URL = os.environ.get("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_POSTGRES_URL is not set")


@pytest.fixture
def alembic(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    reset_engine()
    yield Config(str(config.ROOT / "alembic.ini"))
    reset_engine()


def test_migrations_produce_the_schema_of_the_models(alembic):
    command.downgrade(alembic, "base")
    command.upgrade(alembic, "head")
    engine = create_engine(URL)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == [], diff


def test_migrations_can_be_undone(alembic):
    command.upgrade(alembic, "head")
    command.downgrade(alembic, "base")
    command.upgrade(alembic, "head")


def test_analysis_saved_and_read_back(alembic):
    """JSONB and NUMERIC, on the database used in production."""
    command.upgrade(alembic, "head")
    doc_details, comparison = run_chain(SCENARIO)
    analysis_id = save_analysis(seed_summary(comparison), doc_details, comparison, "completed")
    with new_session() as session:
        a = session.get(Analysis, analysis_id)
        assert a.comparison["totals"] == comparison["totals"]
        po = next(d for d in a.documents if d.document_type == "PO")
        assert po.lines[0].unit_price == Decimal("0.185")
