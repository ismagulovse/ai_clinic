"""Requires a real, separately named MySQL test database."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from clinic_api.main import create_app
from clinic_api.settings import Settings
from clinic_api.settings import TestSettings as IntegrationSettings


def isolated_test_settings() -> IntegrationSettings:
    try:
        settings = IntegrationSettings()
    except ValidationError:
        raise AssertionError(
            "DATABASE_URL and TEST_DATABASE_URL must be configured for integration"
        ) from None
    return settings


@pytest.mark.integration
def test_real_mysql_available():
    settings = isolated_test_settings()  # Validate before opening a connection.
    test_url = settings.test_database_url.get_secret_value()
    app = create_app(Settings(database_url=test_url))
    client = TestClient(app)
    try:
        available = client.get("/api/health")
        assert available.status_code == 200, "Real test MySQL is not reachable"
        assert available.json() == {"api": "ok", "database": "ok"}
    finally:
        app.state.engine.dispose()


@pytest.mark.integration
@pytest.mark.integration_down
def test_real_mysql_unavailable_after_external_stop():
    settings = isolated_test_settings()
    test_url = settings.test_database_url.get_secret_value()
    app = create_app(Settings(database_url=test_url))
    client = TestClient(app)
    try:
        unavailable = client.get("/api/health")
        assert unavailable.status_code == 503
        assert unavailable.json() == {"api": "ok", "database": "unavailable"}
        assert test_url not in unavailable.text
    finally:
        app.state.engine.dispose()
