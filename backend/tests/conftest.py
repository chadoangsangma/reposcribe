import os

# Set required env vars before any app imports
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-test-key")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(autouse=True)
def _use_temp_db(tmp_path, monkeypatch):
    """Every test gets a fresh SQLite database."""
    from app.config import settings
    from app.database import init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "test.db"))
    init_db()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
