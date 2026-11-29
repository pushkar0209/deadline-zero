import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, _normalize_database_url
from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "DEADLINE ZERO"
    assert payload["health"] == "/api/v1/health"


def test_health_endpoint() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "deadline-zero-api"


def test_database_url_normalization_and_production_secret_guard() -> None:
    assert (
        _normalize_database_url("postgres://user:pass@host:5432/db?sslmode=require")
        == "postgresql+asyncpg://user:pass@host:5432/db?ssl=require"
    )
    assert (
        _normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql+asyncpg://user:pass@host:5432/db"
    )
    with pytest.raises(ValueError):
        Settings(environment="production")
