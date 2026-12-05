from fastapi.testclient import TestClient

from clinic_api.main import create_app
from clinic_api.settings import Settings


def test_unexpected_error_has_safe_public_body():
    app = create_app(Settings(database_url="mysql+pymysql://user:secret@localhost/unit"))

    @app.get("/broken")
    def broken():
        raise RuntimeError("mysql+pymysql://user:secret@localhost/unit")

    response = TestClient(app, raise_server_exceptions=False).get("/broken")
    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Внутренняя ошибка сервера"}
    }
    assert "secret" not in response.text
