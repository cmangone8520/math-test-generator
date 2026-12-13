from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given

from app import auth, database, main, openai_client


class FixedDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 4, 15, 12, tzinfo=tz)


TEST_SETUP_CODE = "test-setup-code"


@pytest.fixture(autouse=True)
def isolate_services(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-signing-key-0123456789abcdef")
    monkeypatch.setattr(auth, "_setup_code", TEST_SETUP_CODE)
    monkeypatch.setattr(openai_client, "_get_client", lambda: None)
    monkeypatch.setattr(openai_client, "TTS_CACHE_DIR", str(tmp_path / "tts"))
    monkeypatch.setattr(openai_client, "limiter", openai_client._CallLimiter(per_minute=1000, per_day=10000))
    monkeypatch.setattr(main, "datetime", FixedDateTime)
    auth.get_secret_key.cache_clear()
    yield
    auth.get_secret_key.cache_clear()


@pytest.fixture
def client():
    with TestClient(
        main.app, base_url="http://localhost:8000", raise_server_exceptions=False
    ) as client:
        yield client


@given("an empty application database")
def empty_application(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/api/admin/status").json() == {"admin_exists": False}


@pytest.fixture
def state():
    return {}


@pytest.fixture
def credentials():
    return {
        "username": "operator",
        "password": "test-only-password",
        "setup_code": TEST_SETUP_CODE,
    }


@pytest.fixture
def admin_headers(client, credentials):
    response = client.post("/api/admin/setup", json=credentials)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
