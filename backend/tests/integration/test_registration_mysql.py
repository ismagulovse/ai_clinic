"""Real MySQL contract and transaction checks for patient registration."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text

from clinic_api.main import create_app
from clinic_api.modules.access.models import Patient
from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration


def _payload(login: str) -> dict[str, object]:
    return {
        "login": login,
        "password": "sentinel-test-password",
        "full_name": "Тестовый Пациент",
        "birth_date": "2000-01-15",
        "phone": None,
        "email": "patient@example.test",
    }


@pytest.fixture(scope="module")
def registration_db():
    if os.getenv("TASK002_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK002_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
    settings = DatabaseTestSettings()
    engine = create_engine(settings.test_database_url.get_secret_value())
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("Dedicated TASK-002 test DB must be empty")

    config = Config("alembic.ini")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield settings.test_database_url.get_secret_value()
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in reversed(inspect(engine).get_table_names()):
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def _app(test_url: str):
    from clinic_api.settings import Settings

    return create_app(Settings(database_url=test_url))


def _count(test_url: str, table: str, login: str) -> int:
    engine = create_engine(test_url)
    try:
        with engine.connect() as connection:
            if table == "user_account":
                sql = "SELECT COUNT(*) FROM user_account WHERE login=:login"
            else:
                sql = (
                    "SELECT COUNT(*) FROM patient p "
                    "JOIN user_account u ON u.user_id=p.user_id "
                    "WHERE u.login=:login"
                )
            return int(connection.execute(text(sql), {"login": login}).scalar_one())
    finally:
        engine.dispose()


def test_creates_one_linked_pair_with_hash_and_patient_role(registration_db, caplog):
    login = f"patient_{uuid4().hex[:10]}"
    body = _payload(login)
    body["role"] = "admin"
    response = TestClient(_app(registration_db)).post("/api/access/register", json=body)
    assert response.status_code == 201
    assert response.json()["next_step"] == "consents"
    number = response.json()["patient_number"]
    assert isinstance(number, str) and len(number) >= 6
    assert _count(registration_db, "user_account", login) == 1
    assert _count(registration_db, "patient", login) == 1

    engine = create_engine(registration_db)
    try:
        with engine.connect() as connection:
            saved = connection.execute(
                text(
                    "SELECT u.user_id,u.role,u.password_hash,p.patient_number,p.phone "
                    "FROM user_account u JOIN patient p ON p.user_id=u.user_id "
                    "WHERE u.login=:login"
                ),
                {"login": login},
            ).one()
    finally:
        engine.dispose()
    assert saved.role == "patient"
    assert saved.patient_number == number == str(saved.user_id).zfill(6)
    assert saved.phone is None
    assert saved.password_hash.startswith("$argon2id$")
    assert body["password"] not in saved.password_hash
    assert body["password"] not in response.text
    assert body["password"] not in caplog.text


def test_duplicate_login_is_409_without_new_rows(registration_db):
    login = f"duplicate_{uuid4().hex[:10]}"
    client = TestClient(_app(registration_db))
    assert client.post("/api/access/register", json=_payload(login)).status_code == 201
    response = client.post("/api/access/register", json=_payload(login))
    assert response.status_code == 409
    assert response.json() == {
        "error": {"code": "login_taken", "message": "Логин уже занят"}
    }
    assert _count(registration_db, "user_account", login) == 1
    assert _count(registration_db, "patient", login) == 1


def test_concurrent_same_login_creates_only_one_pair(registration_db):
    login = f"race_{uuid4().hex[:10]}"

    def submit() -> int:
        with TestClient(_app(registration_db)) as client:
            return client.post("/api/access/register", json=_payload(login)).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(pool.map(lambda _: submit(), range(2)))
    assert outcomes == [201, 409]
    assert _count(registration_db, "user_account", login) == 1
    assert _count(registration_db, "patient", login) == 1


def test_invalid_direct_request_has_no_rows(registration_db):
    login = f"invalid_{uuid4().hex[:10]}"
    body = _payload(login)
    body["birth_date"] = (date.today() + timedelta(days=2)).isoformat()
    response = TestClient(_app(registration_db)).post("/api/access/register", json=body)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_registration"
    assert _count(registration_db, "user_account", login) == 0
    assert _count(registration_db, "patient", login) == 0


def test_failure_after_account_flush_rolls_back_both_tables(registration_db):
    login = f"rollback_{uuid4().hex[:10]}"

    def fail_patient_insert(_mapper, _connection, _target):
        raise RuntimeError("synthetic insert failure")

    event.listen(Patient, "before_insert", fail_patient_insert)
    try:
        response = TestClient(
            _app(registration_db), raise_server_exceptions=False
        ).post("/api/access/register", json=_payload(login))
    finally:
        event.remove(Patient, "before_insert", fail_patient_insert)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "sentinel-test-password" not in response.text
    assert _count(registration_db, "user_account", login) == 0
    assert _count(registration_db, "patient", login) == 0
