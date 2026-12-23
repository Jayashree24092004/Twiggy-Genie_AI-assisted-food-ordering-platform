from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import app

client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "Twiggy Genie"


def test_database_health_check_success() -> None:
    mock_session = MagicMock()
    mock_session.execute.return_value = 1

    def override_get_db():
        yield mock_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get("/health/db")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "database": "connected"}
        mock_session.execute.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_database_health_check_failure() -> None:
    mock_session = MagicMock()
    mock_session.execute.side_effect = OperationalError(
        "SELECT 1", {}, Exception("connection refused")
    )

    def override_get_db():
        yield mock_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get("/health/db")
        assert response.status_code == 503
        assert "Database connection failed" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()
