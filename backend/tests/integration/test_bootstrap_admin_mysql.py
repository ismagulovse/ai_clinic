"""First-admin bootstrap against a dedicated, disposable MySQL database."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, inspect, select, text
from sqlalchemy.orm import Session

from clinic_api.main import create_app
from clinic_api.modules.access.bootstrap_admin import (
    _LOCK_NAME,
    BootstrapAdminInput,
    BootstrapError,
    bootstrap_first_admin,
)
from clinic_api.modules.access.models import AdminProfile, UserAccount
from clinic_api.modules.access.passwords import verify_password
from clinic_api.settings import Settings
from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
ORIGIN = "http://127.0.0.1:18054"
INITIAL = "sample-initial-password"
CHANGED = "sample-changed-password"


def _data(login: str = "first-admin") -> BootstrapAdminInput:
    return BootstrapAdminInput(login, "Sample Manager", "Administrator", INITIAL)


@pytest.fixture
def isolated_engine():
    if os.getenv("TASK054_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK054_DEDICATED_TEST_DB=1 for a disposable empty *_test DB")
    url = DatabaseTestSettings().test_database_url.get_secret_value()
    engine = create_engine(url, pool_pre_ping=True)
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("TASK-054 integration DB must be empty")
    config = Config("alembic.ini")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield engine, url
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in reversed(inspect(engine).get_table_names()):
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def _login(client: TestClient, password: str):
    return client.post(
        "/api/access/login",
        json={"login": "first-admin", "password": password},
        headers={"Origin": ORIGIN},
    )


def test_bootstrap_and_first_password_change(isolated_engine):
    engine, url = isolated_engine
    bootstrap_first_admin(engine, _data())
    with Session(engine) as db:
        account = db.scalar(select(UserAccount).where(UserAccount.role == "admin"))
        assert account is not None
        assert account.login == "first-admin"
        assert account.is_active and account.must_change_initial_password
        assert account.password_hash.startswith("$argon2id$")
        assert account.password_hash != INITIAL
        assert verify_password(INITIAL, account.password_hash)
        profile = db.scalar(select(AdminProfile))
        assert profile is not None
        assert (profile.user_id, profile.full_name, profile.position) == (
            account.user_id,
            "Sample Manager",
            "Administrator",
        )
        original_hash = account.password_hash

    for data in (_data(), _data("other-admin")):
        with pytest.raises(BootstrapError, match="уже существует"):
            bootstrap_first_admin(engine, data)
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdminProfile)) == 1
        assert db.scalar(select(UserAccount.password_hash)) == original_hash

    app = create_app(Settings(database_url=url, public_origin=ORIGIN))
    with TestClient(app) as client:
        login = _login(client, INITIAL)
        assert login.status_code == 200
        assert login.json() == {"role": "admin", "next_step": "change_password"}
        old_token = client.cookies.get("clinic_session")
        assert client.get("/api/access/me").status_code == 403
        changed = client.post(
            "/api/access/change-initial-password",
            json={"current_password": INITIAL, "new_password": CHANGED},
            headers={"Origin": ORIGIN},
        )
        assert changed.status_code == 204
        assert client.get("/api/access/me").json()["role"] == "admin"
        assert _login(client, INITIAL).status_code == 401
        assert _login(client, CHANGED).status_code == 200
    with TestClient(app) as stale:
        assert (
            stale.get(
                "/api/access/me", headers={"Cookie": f"clinic_session={old_token}"}
            ).status_code
            == 401
        )


def test_bootstrap_collision_rollback_and_public_registration(isolated_engine):
    engine, url = isolated_engine
    with Session(engine) as db, db.begin():
        db.add(
            UserAccount(login="taken", password_hash="synthetic-hash", role="patient")
        )
    with pytest.raises(BootstrapError, match="Логин уже занят"):
        bootstrap_first_admin(engine, _data("taken"))

    def fail_profile(*args):
        raise RuntimeError("profile write failed")

    event.listen(AdminProfile, "before_insert", fail_profile)
    try:
        with pytest.raises(RuntimeError, match="profile write failed"):
            bootstrap_first_admin(engine, _data())
    finally:
        event.remove(AdminProfile, "before_insert", fail_profile)
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdminProfile)) == 0
        assert db.scalar(select(func.count()).select_from(UserAccount)) == 1
    bootstrap_first_admin(engine, _data())

    app = create_app(Settings(database_url=url, public_origin=ORIGIN))
    with TestClient(app) as client:
        response = client.post(
            "/api/access/register",
            json={
                "login": "public-patient",
                "password": "sample-password",
                "full_name": "Sample Patient",
                "birth_date": "1990-01-01",
                "email": "sample@example.test",
                "role": "admin",
            },
        )
        assert response.status_code == 201
    with Session(engine) as db:
        patient = db.scalar(
            select(UserAccount).where(UserAccount.login == "public-patient")
        )
        assert patient is not None and patient.role == "patient"
        assert db.scalar(select(func.count()).select_from(AdminProfile)) == 1


def test_concurrent_bootstrap_creates_only_one_admin(isolated_engine):
    engine, _ = isolated_engine

    def attempt(login):
        try:
            bootstrap_first_admin(engine, _data(login))
            return "created"
        except BootstrapError:
            return "refused"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["first-admin", "other-admin"]))
    assert sorted(results) == ["created", "refused"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdminProfile)) == 1
        assert db.scalar(select(func.count()).select_from(UserAccount)) == 1


def test_lock_refusal_does_not_write(isolated_engine):
    engine, _ = isolated_engine
    with engine.connect() as holder:
        assert (
            holder.scalar(text("SELECT GET_LOCK(:name, 1)"), {"name": _LOCK_NAME}) == 1
        )
        holder.commit()
        try:
            with pytest.raises(BootstrapError, match="блокировку"):
                bootstrap_first_admin(engine, _data())
        finally:
            holder.scalar(text("SELECT RELEASE_LOCK(:name)"), {"name": _LOCK_NAME})
            holder.commit()
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(UserAccount)) == 0
