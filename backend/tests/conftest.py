"""Pytest fixtures providing isolated temp SQLite database and FastAPI TestClient."""

import os
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient

_TMP_DIR = tempfile.mkdtemp(prefix="fare_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'fare_test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-fare-suite-32-chars"
os.environ["AFFILIATE_WEBHOOK_SECRET"] = "test-affiliate-secret"
os.environ["ENABLE_TARIFF_ESTIMATES"] = "true"

from app.main import app  # noqa: E402
from app.services.cache import get_cache  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as tc:
        yield tc


@pytest.fixture(autouse=True)
def clear_cache_between_tests():
    get_cache().clear()
    yield
