"""Requires a real, separately named MySQL test database."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from clinic_api.main import create_app
from clinic_api.settings import TestSettings as IntegrationSettings

pytestmark = pytest.mark.integration


def isolated_test_settings() -> IntegrationSettings:
    try:
        settings = IntegrationSettings()
    except ValidationError:
        raise AssertionError(
            "DATABASE_URL and TEST_DATABASE_URL must be configured for integration"
        ) from None
    ordinary = make_url(settings.database_url.get_secret_value())
    test = make_url(settings.test_database_url.get_secret_value())
    if test.drivername != "mysql+pymysql":
        pytest.fail("TEST_DATABASE_URL must use mysql+pymysql", pytrace=False)
    if test == ordinary or not test.database or not test.database.endswith("_test"):
        pytest.fail(
            "TEST_DATABASE_URL must name a distinct *_test database", pytrace=False
        )
    return settings


def test_real_mysql_then_unavailable():
    settings = isolated_test_settings()  # Validate before opening a connection.
    test_url = settings.test_database_url.get_secret_value()
    app = create_app(
        IntegrationSettings(database_url=test_url, test_database_url=test_url)
    )
    client = TestClient(app)
    try:
        available = client.get("/api/health")
        assert available.status_code == 200, "Real test MySQL is not reachable"
        assert available.json() == {"api": "ok", "database": "ok"}

        app.state.engine.dispose()
        # Simulate the test DB disappearing after a successful check.
        from clinic_api.database import make_engine

        stopped_url = make_url(test_url).set(host="127.0.0.1", port=1)
        app.state.engine = make_engine(
            stopped_url.render_as_string(hide_password=False)
        )
        unavailable = client.get("/api/health")
        assert unavailable.status_code == 503
        assert unavailable.json() == {"api": "ok", "database": "unavailable"}
        assert test_url not in unavailable.text
    finally:
        app.state.engine.dispose()
