"""Exercise both revisions on an explicitly dedicated, initially empty MySQL DB."""

import os
from datetime import date, datetime, timezone

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError

from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration

_TASK_TABLES = (
    "doctor_service",
    "patient_consent",
    "insurance_policy",
    "admin_profile",
    "doctor",
    "patient",
    "consent_form",
    "service",
    "user_account",
    "alembic_version",
)


def _alembic(connection: Connection, revision: str) -> None:
    config = Config("alembic.ini")
    config.attributes["connection"] = connection
    command.upgrade(config, revision)


def _insert(engine: Engine, statement: str, **values: object) -> int:
    with engine.begin() as connection:
        return int(connection.execute(text(statement), values).lastrowid)


def _reject(engine: Engine, statement: str, code: int, **values: object) -> None:
    with pytest.raises(DBAPIError) as caught:
        with engine.begin() as connection:
            connection.execute(text(statement), values)
    assert caught.value.orig.args[0] == code


@pytest.fixture
def isolated_mysql() -> Engine:
    if os.getenv("TASK050_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK050_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
    settings = DatabaseTestSettings()
    engine = create_engine(settings.test_database_url.get_secret_value())
    existing = inspect(engine).get_table_names()
    if existing:
        engine.dispose()
        pytest.fail(f"Dedicated test DB must be empty; found {len(existing)} tables")
    try:
        yield engine
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in _TASK_TABLES:
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def test_common_revisions_preserve_data_and_enforce_constraints(
    isolated_mysql: Engine,
) -> None:
    engine = isolated_mysql
    with engine.connect() as connection:
        _alembic(connection, "001_common_core")

    expected_a = set(_TASK_TABLES) - {"doctor_service"}
    assert set(inspect(engine).get_table_names()) == expected_a
    with engine.connect() as connection:
        _alembic(connection, "001_common_core")
    assert set(inspect(engine).get_table_names()) == expected_a

    patient_user = _insert(
        engine,
        "INSERT INTO user_account (login,password_hash,role) "
        "VALUES (:login,:hash,'patient')",
        login="patient-example",
        hash="hash-example",
    )
    doctor_user = _insert(
        engine,
        "INSERT INTO user_account "
        "(login,password_hash,role,must_change_initial_password) "
        "VALUES (:login,:hash,'doctor',1)",
        login="doctor-example",
        hash="hash-example",
    )
    admin_user = _insert(
        engine,
        "INSERT INTO user_account "
        "(login,password_hash,role,must_change_initial_password) "
        "VALUES (:login,:hash,'admin',1)",
        login="admin-example",
        hash="hash-example",
    )
    patient_id = _insert(
        engine,
        "INSERT INTO patient (user_id,patient_number,full_name,birth_date,email) "
        "VALUES (:user_id,:number,:name,:birth,:email)",
        user_id=patient_user,
        number="0000123",
        name="Тестовый пациент",
        birth=date(2000, 1, 1),
        email="example@invalid.test",
    )
    doctor_id = _insert(
        engine,
        "INSERT INTO doctor (user_id,full_name,position,specialty) "
        "VALUES (:user_id,:name,:position,:specialty)",
        user_id=doctor_user,
        name="Тестовый врач",
        position="Врач",
        specialty="Терапия",
    )
    _insert(
        engine,
        "INSERT INTO admin_profile (user_id,full_name,position) "
        "VALUES (:user_id,:name,:position)",
        user_id=admin_user,
        name="Тестовый администратор",
        position="Администратор",
    )
    _insert(
        engine,
        "INSERT INTO insurance_policy "
        "(patient_id,policy_type,policy_number,insurer_name) "
        "VALUES (:patient_id,'oms',:number,:insurer)",
        patient_id=patient_id,
        number="0000456",
        insurer="Учебный страховщик",
    )
    consent_form_id = _insert(
        engine,
        "INSERT INTO consent_form "
        "(document_number,version,title,document_ref,effective_from,is_required) "
        "VALUES ('123/2021','1','Учебное согласие','demo:consent',:date,1)",
        date=date(2026, 1, 1),
    )
    _insert(
        engine,
        "INSERT INTO patient_consent "
        "(patient_id,consent_form_id,signed_at,signing_method,evidence_ref) "
        "VALUES (:patient_id,:form_id,:signed,'checkbox','demo:evidence')",
        patient_id=patient_id,
        form_id=consent_form_id,
        signed=datetime(2026, 12, 5, tzinfo=timezone.utc).replace(tzinfo=None),
    )
    service_id = _insert(
        engine,
        "INSERT INTO service (code,name,kind) "
        "VALUES ('CONSULT_THERAPY','Учебная консультация','consultation')",
    )

    _reject(
        engine,
        "INSERT INTO user_account (login,password_hash,role) "
        "VALUES ('patient-example','hash','patient')",
        1062,
    )
    _reject(
        engine,
        "INSERT INTO patient (user_id,patient_number,full_name,birth_date) "
        "VALUES (:user_id,'0000123','Другой',:birth)",
        1062,
        user_id=doctor_user,
        birth=date(2000, 1, 1),
    )
    _reject(
        engine,
        "INSERT INTO patient (user_id,patient_number,full_name,birth_date) "
        "VALUES (999999,'0000777','Другой',:birth)",
        1452,
        birth=date(2000, 1, 1),
    )
    _reject(
        engine,
        "INSERT INTO service (code,name,kind) "
        "VALUES ('CONSULT_THERAPY','Другой','consultation')",
        1062,
    )
    _reject(
        engine,
        "INSERT INTO consent_form "
        "(document_number,version,title,document_ref,effective_from,is_required) "
        "VALUES ('123/2021','1','Дубль','demo:other',:date,1)",
        1062,
        date=date(2026, 1, 1),
    )
    _reject(
        engine,
        "INSERT INTO insurance_policy "
        "(patient_id,policy_type,policy_number,insurer_name) "
        "VALUES (:patient_id,'oms','0000456','Учебный страховщик')",
        1062,
        patient_id=patient_id,
    )
    for field in ("policy_type", "policy_number", "insurer_name"):
        for whitespace in ("", "   ", "\t", "\n", " \t\n\r ", "\u00a0", "\u2003"):
            values = {
                "patient_id": patient_id,
                "policy_type": "oms",
                "policy_number": "OTHER",
                "insurer_name": "Учебный страховщик",
            }
            values[field] = whitespace
            _reject(
                engine,
                "INSERT INTO insurance_policy "
                "(patient_id,policy_type,policy_number,insurer_name) "
                "VALUES (:patient_id,:policy_type,:policy_number,:insurer_name)",
                3819,
                **values,
            )
    _reject(
        engine,
        "INSERT INTO insurance_policy "
        "(patient_id,policy_type,policy_number,insurer_name) "
        "VALUES (:patient_id,'oms','OTHER',NULL)",
        1048,
        patient_id=patient_id,
    )

    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT patient_number FROM patient")) == "0000123"
        )
        assert (
            connection.scalar(text("SELECT policy_number FROM insurance_policy"))
            == "0000456"
        )
        assert connection.scalar(text("SELECT COUNT(*) FROM user_account")) == 3
        assert connection.scalar(text("SELECT COUNT(*) FROM patient_consent")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM service")) == 1
        assert "password" not in {
            col["name"] for col in inspect(connection).get_columns("user_account")
        }

    with engine.connect() as connection:
        _alembic(connection, "002_doctor_service")
    assert set(inspect(engine).get_table_names()) == set(_TASK_TABLES)
    _insert(
        engine,
        "INSERT INTO doctor_service (doctor_id,service_id) "
        "VALUES (:doctor_id,:service_id)",
        doctor_id=doctor_id,
        service_id=service_id,
    )
    _reject(
        engine,
        "INSERT INTO doctor_service (doctor_id,service_id) "
        "VALUES (:doctor_id,:service_id)",
        1062,
        doctor_id=doctor_id,
        service_id=service_id,
    )
    _reject(
        engine,
        "INSERT INTO doctor_service (doctor_id,service_id) VALUES (:doctor_id,999999)",
        1452,
        doctor_id=doctor_id,
    )
    _reject(
        engine,
        "INSERT INTO doctor_service (doctor_id,service_id) VALUES (999999,:service_id)",
        1452,
        service_id=service_id,
    )
    with engine.connect() as connection:
        _alembic(connection, "002_doctor_service")
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version"))
            == "002_doctor_service"
        )
        assert connection.scalar(text("SELECT COUNT(*) FROM user_account")) == 3
        assert connection.scalar(text("SELECT COUNT(*) FROM patient")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM doctor")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM admin_profile")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM insurance_policy")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM patient_consent")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM service")) == 1
        assert connection.scalar(text("SELECT COUNT(*) FROM doctor_service")) == 1
