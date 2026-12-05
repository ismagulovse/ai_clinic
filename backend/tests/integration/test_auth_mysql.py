"""Password login, revocation and first-password change on isolated MySQL."""

import os
from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session

from clinic_api.main import create_app
from clinic_api.modules.access import auth_router as auth_module
from clinic_api.modules.access.models import AuthSession, UserAccount
from clinic_api.modules.access.passwords import hash_password
from clinic_api.modules.access.sessions import utc_now
from clinic_api.settings import Settings
from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
ORIGIN = "http://127.0.0.1:18007"
PASSWORD = "sample-password-123"


@pytest.fixture
def auth_app():
    if os.getenv("TASK007_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK007_DEDICATED_TEST_DB=1 for a disposable empty *_test DB")
    test_settings = DatabaseTestSettings()
    url = test_settings.test_database_url.get_secret_value()
    engine = create_engine(url)
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("TASK-007 integration DB must be empty")
    config = Config("alembic.ini")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        with Session(engine) as db, db.begin():
            db.add_all(
                [
                    UserAccount(
                        login="patient007",
                        password_hash=hash_password(PASSWORD),
                        role="patient",
                    ),
                    UserAccount(
                        login="doctor007",
                        password_hash=hash_password(PASSWORD),
                        role="doctor",
                        must_change_initial_password=True,
                    ),
                    UserAccount(
                        login="inactive007",
                        password_hash=hash_password(PASSWORD),
                        role="admin",
                        is_active=False,
                    ),
                ]
            )
        app = create_app(Settings(database_url=url, public_origin=ORIGIN))
        yield app, engine
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in reversed(inspect(engine).get_table_names()):
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def _login(client: TestClient, login: str, password: str = PASSWORD):
    return client.post(
        "/api/access/login",
        json={"login": login, "password": password},
        headers={"Origin": ORIGIN},
    )


def test_invalid_inactive_and_origin_do_not_create_session(auth_app, monkeypatch):
    app, engine = auth_app
    verified_hashes: list[str] = []
    real_verify = auth_module.verify_password

    def trace_verify(plain: str, digest: str) -> bool:
        verified_hashes.append(digest)
        return real_verify(plain, digest)

    monkeypatch.setattr(auth_module, "verify_password", trace_verify)
    with TestClient(app) as client:
        unknown = _login(client, "missing007")
        wrong = _login(client, "patient007", "wrong")
        inactive = _login(client, "inactive007")
        assert len(verified_hashes) == 3
        assert (
            verified_hashes[0] == verified_hashes[2] == auth_module._DUMMY_PASSWORD_HASH
        )
        assert verified_hashes[1] != auth_module._DUMMY_PASSWORD_HASH
        assert [response.status_code for response in (unknown, wrong, inactive)] == [
            401
        ] * 3
        assert unknown.json() == wrong.json() == inactive.json()
        assert all(
            "set-cookie" not in response.headers
            for response in (unknown, wrong, inactive)
        )
        forbidden = client.post(
            "/api/access/login",
            json={"login": "patient007", "password": PASSWORD},
            headers={"Origin": "http://evil.example"},
        )
        assert forbidden.status_code == 403
        malformed = client.post(
            "/api/access/login",
            json={"login": "patient007", "password": {"secret": PASSWORD}},
            headers={"Origin": ORIGIN},
        )
        assert malformed.status_code == 400
        assert PASSWORD not in malformed.text
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AuthSession)) == 0


def test_patient_login_logout_and_expiry(auth_app):
    app, engine = auth_app
    with TestClient(app) as client:
        login = _login(client, "patient007")
        assert login.status_code == 200
        assert login.json() == {"role": "patient", "next_step": "account"}
        assert PASSWORD not in login.text
        cookie = login.headers["set-cookie"]
        assert "HttpOnly" in cookie and "SameSite=strict" in cookie
        assert "Secure" not in cookie and "Max-Age=1800" in cookie
        assert login.headers["cache-control"] == "no-store"
        old_token = client.cookies.get("clinic_session")
        assert old_token
        assert client.get("/api/access/session").json() == {
            "role": "patient",
            "must_change_initial_password": False,
        }
        assert client.get("/api/access/me").status_code == 200
        with Session(engine) as db:
            row = db.scalar(select(AuthSession))
            assert row is not None and row.token_hash != old_token
            assert PASSWORD not in row.token_hash
        assert (
            client.post("/api/access/logout", headers={"Origin": ORIGIN}).status_code
            == 204
        )
        assert client.get("/api/access/me").status_code == 401
    with TestClient(app) as stale:
        assert (
            stale.get(
                "/api/access/me", headers={"Cookie": f"clinic_session={old_token}"}
            ).status_code
            == 401
        )
    with Session(engine) as db, db.begin():
        row = db.scalar(select(AuthSession))
        assert row is not None and row.revoked_at is not None
        row.revoked_at = None
        row.created_at = utc_now() - timedelta(hours=1)
        row.expires_at = utc_now() - timedelta(minutes=30)
    with TestClient(app) as expired:
        assert (
            expired.get(
                "/api/access/me", headers={"Cookie": f"clinic_session={old_token}"}
            ).status_code
            == 401
        )


def test_first_password_change_rotates_session_and_hash(auth_app):
    app, engine = auth_app
    new_password = "changed-password-456"
    with TestClient(app) as client:
        login = _login(client, "doctor007")
        assert login.status_code == 200
        assert login.json()["next_step"] == "change_password"
        old_token = client.cookies.get("clinic_session")
        assert client.get("/api/access/session").status_code == 200
        assert client.get("/api/access/me").status_code == 403
        wrong = client.post(
            "/api/access/change-initial-password",
            json={"current_password": "wrong", "new_password": new_password},
            headers={"Origin": ORIGIN},
        )
        assert wrong.status_code == 400
        assert client.get("/api/access/me").status_code == 403
        changed = client.post(
            "/api/access/change-initial-password",
            json={"current_password": PASSWORD, "new_password": new_password},
            headers={"Origin": ORIGIN},
        )
        assert changed.status_code == 204
        assert client.cookies.get("clinic_session") != old_token
        assert client.get("/api/access/me").json()["role"] == "doctor"
        assert _login(client, "doctor007", PASSWORD).status_code == 401
        assert _login(client, "doctor007", new_password).status_code == 200
    with TestClient(app) as stale:
        assert (
            stale.get(
                "/api/access/me", headers={"Cookie": f"clinic_session={old_token}"}
            ).status_code
            == 401
        )
    with Session(engine) as db:
        user = db.scalar(select(UserAccount).where(UserAccount.login == "doctor007"))
        assert user is not None and not user.must_change_initial_password
        assert PASSWORD not in user.password_hash


def test_deactivation_rejects_existing_session(auth_app):
    app, engine = auth_app
    with TestClient(app) as client:
        assert _login(client, "patient007").status_code == 200
        with Session(engine) as db, db.begin():
            user = db.scalar(
                select(UserAccount).where(UserAccount.login == "patient007")
            )
            assert user is not None
            user.is_active = False
        assert client.get("/api/access/me").status_code == 401
