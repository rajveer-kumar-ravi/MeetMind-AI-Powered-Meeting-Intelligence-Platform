"""Pytest fixtures providing isolated test database, temporary storage, and FastAPI TestClient."""

import os
from pathlib import Path
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

# Configure isolated test environment before importing app settings
_tmp_root = tempfile.mkdtemp(prefix="meetmind_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_root}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp_root}/uploads"
os.environ["FAISS_INDEX_DIR"] = f"{_tmp_root}/faiss"
os.environ["PROCESSING_MODE"] = "local"
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"

from app.core.config import get_settings
get_settings.cache_clear()

from app.database.base import Base
from app.database.session import get_db
from app.main import app


TEST_ENGINE = create_engine(
    os.environ["DATABASE_URL"],
    connect_args={"check_same_thread": False},
)


@event.listens_for(TEST_ENGINE, "connect")
def _sqlite_fk(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="function", autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield


@pytest.fixture()
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str, name: str = "Test User", password: str = "StrongPass123!") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
