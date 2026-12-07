"""Shared pytest fixtures.

The application reads its settings at import time, so the test database URL is
exported before ``app.main`` is imported. Each test session gets an isolated
SQLite file seeded with the demo data.
"""

import os
import tempfile

import pytest

_TMP_DIR = tempfile.mkdtemp(prefix="parkflow-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR}/test.db"
os.environ["SEED_DEMO"] = "true"
os.environ["SECRET_KEY"] = "test-secret-key"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

TEST_CARD = {
    "card_number": "4111 1111 1111 1111",
    "card_holder": "TEST DRIVER",
    "expiry": "12/29",
    "cvv": "123",
}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


def auth_headers(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def driver_headers(client):
    return auth_headers(client, "driver@parkflow.by", "driver123")


@pytest.fixture(scope="session")
def admin_headers(client):
    return auth_headers(client, "admin@parkflow.by", "admin123")


@pytest.fixture(scope="session")
def operator_headers(client):
    return auth_headers(client, "operator@parkflow.by", "operator123")
