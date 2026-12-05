from fastapi.testclient import TestClient

from clinic_api.main import create_app
from clinic_api.settings import Settings


def test_health_checks_database_on_every_request_and_hides_url(monkeypatch):
    statuses = iter([True, False])
    monkeypatch.setattr(
        "clinic_api.health.database_is_available", lambda _engine: next(statuses)
    )
    app = create_app(Settings(database_url="mysql+pymysql://user:secret@localhost/unit"))
    client = TestClient(app)

    available = client.get("/api/health")
    unavailable = client.get("/api/health")

    assert available.status_code == 200
    assert available.json() == {"api": "ok", "database": "ok"}
    assert unavailable.status_code == 503
    assert unavailable.json() == {"api": "ok", "database": "unavailable"}
    assert "secret" not in unavailable.text


def test_database_exception_does_not_escape(monkeypatch):
    def fail(_engine):
        raise RuntimeError("mysql+pymysql://user:secret@localhost/unit")

    monkeypatch.setattr("clinic_api.database.Engine.connect", fail)
    app = create_app(Settings(database_url="mysql+pymysql://user:secret@localhost/unit"))
    response = TestClient(app).get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"api": "ok", "database": "unavailable"}
    assert "secret" not in response.text
