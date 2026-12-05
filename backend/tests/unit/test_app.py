from fastapi import FastAPI
from fastapi.testclient import TestClient

from clinic_api.main import create_app
from clinic_api.modules.registry import MODULE_ROUTERS
from clinic_api.settings import Settings


def test_single_app_with_six_module_attachment_points(monkeypatch):
    monkeypatch.setattr("clinic_api.health.database_is_available", lambda _engine: True)
    app = create_app(Settings(database_url="mysql+pymysql://unit:unit@localhost/unit"))
    assert isinstance(app, FastAPI)
    assert set(MODULE_ROUTERS) == {
        "access", "scheduling", "medical_records", "imports",
        "notifications", "reporting",
    }
    assert len({id(router) for router in MODULE_ROUTERS.values()}) == 6
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"api": "ok", "database": "ok"}
