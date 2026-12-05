"""Registration errors must not echo request values."""

from fastapi.testclient import TestClient

from clinic_api.main import create_app
from clinic_api.settings import Settings


def test_invalid_registration_returns_fixed_400_without_input(caplog):
    app = create_app(Settings(database_url="mysql+pymysql://unit:unit@localhost/unit"))
    client = TestClient(app, raise_server_exceptions=False)
    secret = "sentinel-password-never-log"
    response = client.post(
        "/api/access/register",
        json={"login": "patient_1", "password": secret},
    )
    assert response.status_code == 400
    assert response.json() == {
        "error": {"code": "invalid_registration", "message": "Проверьте данные формы"}
    }
    assert secret not in response.text
    assert secret not in caplog.text


def test_malformed_json_has_same_safe_error():
    app = create_app(Settings(database_url="mysql+pymysql://unit:unit@localhost/unit"))
    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/access/register",
        content=b'{"password":"sentinel-password",',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_registration"
    assert "sentinel-password" not in response.text
