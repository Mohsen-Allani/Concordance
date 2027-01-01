"""Shared fixtures.

The environment variables are set BEFORE any import of `concordance`: the tests never
touch the development database or keys, even if a .env file exists at the root of the
project (python-dotenv never overwrites a variable already set).
"""

import os
import shutil
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite://"                    # database in memory
os.environ["SECRET_KEY"] = "test-key-0123456789abcdef-0123456789"
os.environ["CONCORDANCE_SEMANTIC_VETO"] = "0"                # no embedding model
os.environ.pop("GEMINI_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from concordance import accounts, config  # noqa: E402
from concordance.db import Base, get_engine, reset_engine  # noqa: E402
from concordance.webapp.main import app  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
USER_EMAIL = "user@example.com"
USER_PASSWORD = "password123"


@pytest.fixture
def db():
    """Empty SQLite database, its schema created from the models."""
    reset_engine()
    engine = get_engine()
    assert engine.dialect.name == "sqlite", "the tests must never use a real database"
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    reset_engine()


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Temporary project root: its own data/outputs, data/uploads and samples/."""
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "OUTPUTS_DIR", tmp_path / "data" / "outputs")
    monkeypatch.setattr(config, "UPLOADS_DIR", tmp_path / "data" / "uploads")
    monkeypatch.setattr(config, "SAMPLES_DIR", tmp_path / "samples")
    (tmp_path / "samples").mkdir()
    shutil.copy(REPO / "samples" / "native_sample.pdf", tmp_path / "samples")
    return tmp_path


@pytest.fixture
def client(db):
    return TestClient(app)


@pytest.fixture
def auth(client):
    """Authentication headers of an existing user."""
    accounts.create_user("Test User", USER_EMAIL, USER_PASSWORD)
    r = client.post("/api/auth/token",
                    data={"username": USER_EMAIL, "password": USER_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
