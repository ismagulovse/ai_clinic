"""Exercise TASK-051 after populated TASK-050 data on a disposable MySQL DB."""

import os
from datetime import date, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError

from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration

_TASK_TABLES = (
    "appointment",
    "schedule_slot",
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


def _upgrade(connection: Connection, revision: str) -> None:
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


def _appointment(
    engine: Engine,
    *,
    patient_id: int,
    slot_id: int,
    service_id: int,
    policy_id: int,
    request_id: str,
    reason: str | None = None,
    source: str = "patient",
) -> int:
    return _insert(
        engine,
        "INSERT INTO appointment "
        "(patient_id,slot_id,service_id,policy_id,request_id,"
        "booking_source,reason,created_at) "
        "VALUES (:patient,:slot,:service,:policy,:request,:source,:reason,:created)",
        patient=patient_id,
        slot=slot_id,
        service=service_id,
        policy=policy_id,
        request=request_id,
        source=source,
        reason=reason,
        created=datetime(2026, 12, 5, 9, 0),
    )


@pytest.fixture
def isolated_mysql() -> Engine:
    if os.getenv("TASK051_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK051_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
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


def test_schedule_revision_preserves_profiles_and_enforces_history(
    isolated_mysql: Engine,
) -> None:
    engine = isolated_mysql
    with engine.connect() as connection:
        _upgrade(connection, "002_doctor_service")

    patient_user = _insert(
        engine,
        "INSERT INTO user_account (login,password_hash,role) "
        "VALUES ('schedule-patient','hash-demo','patient')",
    )
    other_user = _insert(
        engine,
        "INSERT INTO user_account (login,password_hash,role) "
        "VALUES ('schedule-other','hash-demo','patient')",
    )
    doctor_user = _insert(
        engine,
        "INSERT INTO user_account (login,password_hash,role) "
        "VALUES ('schedule-doctor','hash-demo','doctor')",
    )
    patient_id = _insert(
        engine,
        "INSERT INTO patient (user_id,patient_number,full_name,birth_date,email) "
        "VALUES (:user,'0000051','Тестовый пациент',:birth,'schedule@example.test')",
        user=patient_user,
        birth=date(2000, 1, 1),
    )
    other_patient_id = _insert(
        engine,
        "INSERT INTO patient (user_id,patient_number,full_name,birth_date,email) "
        "VALUES (:user,'0000052','Другой пациент',:birth,'other@example.test')",
        user=other_user,
        birth=date(2000, 1, 2),
    )
    doctor_id = _insert(
        engine,
        "INSERT INTO doctor (user_id,full_name,position,specialty) "
        "VALUES (:user,'Тестовый врач','Врач','Терапия')",
        user=doctor_user,
    )
    policy_id = _insert(
        engine,
        "INSERT INTO insurance_policy "
        "(patient_id,policy_type,policy_number,insurer_name) "
        "VALUES (:patient,'oms','0000051','Учебный страховщик')",
        patient=patient_id,
    )
    service_id = _insert(
        engine,
        "INSERT INTO service (code,name,kind) "
        "VALUES ('TEST_CONSULT','Учебная консультация','consultation')",
    )
    _insert(
        engine,
        "INSERT INTO doctor_service (doctor_id,service_id) VALUES (:doctor,:service)",
        doctor=doctor_id,
        service=service_id,
    )
    with engine.begin() as connection:
        original = connection.execute(
            text("SELECT patient_number FROM patient WHERE patient_id=:id"),
            {"id": patient_id},
        ).scalar_one()
    assert original == "0000051"

    with engine.connect() as connection:
        _upgrade(connection, "003_schedule_appointment")
    assert {"schedule_slot", "appointment"} <= set(inspect(engine).get_table_names())
    with engine.begin() as connection:
        assert (
            connection.execute(
                text("SELECT patient_number FROM patient WHERE patient_id=:id"),
                {"id": patient_id},
            ).scalar_one()
            == original
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM doctor_service WHERE doctor_id=:id"),
                {"id": doctor_id},
            ).scalar_one()
            == 1
        )

    slot_id = _insert(
        engine,
        "INSERT INTO schedule_slot (doctor_id,starts_at,ends_at) "
        "VALUES (:doctor,:start,:end)",
        doctor=doctor_id,
        start=datetime(2026, 12, 6, 10, 0),
        end=datetime(2026, 12, 6, 10, 30),
    )
    second_slot_id = _insert(
        engine,
        "INSERT INTO schedule_slot (doctor_id,starts_at,ends_at) "
        "VALUES (:doctor,:start,:end)",
        doctor=doctor_id,
        start=datetime(2026, 12, 6, 11, 0),
        end=datetime(2026, 12, 6, 11, 30),
    )
    _reject(
        engine,
        "INSERT INTO schedule_slot (doctor_id,starts_at,ends_at) "
        "VALUES (:doctor,:start,:end)",
        1062,
        doctor=doctor_id,
        start=datetime(2026, 12, 6, 10, 0),
        end=datetime(2026, 12, 6, 10, 30),
    )
    _reject(
        engine,
        "INSERT INTO schedule_slot (doctor_id,starts_at,ends_at) "
        "VALUES (:doctor,:start,:end)",
        1452,
        doctor=999999,
        start=datetime(2026, 12, 6, 12, 0),
        end=datetime(2026, 12, 6, 12, 30),
    )
    _reject(
        engine,
        "INSERT INTO schedule_slot (doctor_id,starts_at,ends_at) "
        "VALUES (:doctor,:start,:end)",
        3819,
        doctor=doctor_id,
        start=datetime(2026, 12, 6, 12, 30),
        end=datetime(2026, 12, 6, 12, 0),
    )
    first_id = _appointment(
        engine,
        patient_id=patient_id,
        slot_id=slot_id,
        service_id=service_id,
        policy_id=policy_id,
        request_id="task051-first",
    )
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE appointment SET late_notice_at=:at WHERE appointment_id=:id"),
            {"at": datetime(2026, 12, 6, 9, 30), "id": first_id},
        )
        row = (
            connection.execute(
                text(
                    "SELECT status,reason,late_notice_at,active_slot_id "
                    "FROM appointment WHERE appointment_id=:id"
                ),
                {"id": first_id},
            )
            .mappings()
            .one()
        )
    assert row["status"] == "booked"
    assert row["reason"] is None
    assert row["late_notice_at"] == datetime(2026, 12, 6, 9, 30)
    assert row["active_slot_id"] == slot_id
    _reject(
        engine,
        "UPDATE appointment SET status='unknown' WHERE appointment_id=:id",
        3819,
        id=first_id,
    )
    _reject(
        engine,
        "UPDATE appointment SET booking_source='unknown' WHERE appointment_id=:id",
        3819,
        id=first_id,
    )
    for invalid_status in ("CANCELLED", "Booked", "NO_SHOW"):
        _reject(
            engine,
            "UPDATE appointment SET status=:status WHERE appointment_id=:id",
            3819,
            status=invalid_status,
            id=first_id,
        )
    for invalid_source in ("LIVE_QUEUE", "Patient", "OFFLINE"):
        _reject(
            engine,
            "UPDATE appointment SET booking_source=:source WHERE appointment_id=:id",
            3819,
            source=invalid_source,
            id=first_id,
        )

    valid = dict(
        patient_id=patient_id,
        slot_id=second_slot_id,
        service_id=service_id,
        policy_id=policy_id,
    )
    _reject(
        engine,
        "INSERT INTO appointment "
        "(patient_id,slot_id,service_id,policy_id,request_id,"
        "booking_source,created_at) "
        "VALUES (:patient,:slot,:service,:policy,:request,'patient',:created)",
        1062,
        patient=patient_id,
        slot=second_slot_id,
        service=service_id,
        policy=policy_id,
        request="task051-first",
        created=datetime(2026, 12, 5, 9, 0),
    )
    for name, bad_value in (
        ("patient_id", 999999),
        ("slot_id", 999999),
        ("service_id", 999999),
        ("policy_id", 999999),
        ("patient_id", other_patient_id),
    ):
        fields = dict(valid)
        fields[name] = bad_value
        with pytest.raises(DBAPIError) as caught:
            _appointment(engine, request_id=f"bad-{name}-{bad_value}", **fields)
        assert caught.value.orig.args[0] == 1452

    with engine.begin() as connection:
        connection.execute(
            text("UPDATE appointment SET status='cancelled' WHERE appointment_id=:id"),
            {"id": first_id},
        )
    replacement_id = _appointment(
        engine,
        patient_id=patient_id,
        slot_id=slot_id,
        service_id=service_id,
        policy_id=policy_id,
        request_id="task051-replacement",
        reason="Проверка текстовой причины",
        source="live_queue",
    )
    with engine.begin() as connection:
        rows = (
            connection.execute(
                text(
                    "SELECT appointment_id,status,reason,booking_source,active_slot_id "
                    "FROM appointment WHERE slot_id=:slot ORDER BY appointment_id"
                ),
                {"slot": slot_id},
            )
            .mappings()
            .all()
        )
    assert len(rows) == 2
    assert rows[0]["status"] == "cancelled" and rows[0]["active_slot_id"] is None
    assert rows[1]["appointment_id"] == replacement_id
    assert rows[1]["reason"] == "Проверка текстовой причины"
    assert rows[1]["booking_source"] == "live_queue"
    with pytest.raises(DBAPIError) as caught:
        _appointment(
            engine,
            patient_id=patient_id,
            slot_id=slot_id,
            service_id=service_id,
            policy_id=policy_id,
            request_id="task051-third",
        )
    assert caught.value.orig.args[0] == 1062
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE appointment SET status='no_show' WHERE appointment_id=:id"),
            {"id": replacement_id},
        )
        assert (
            connection.execute(
                text("SELECT active_slot_id FROM appointment WHERE appointment_id=:id"),
                {"id": replacement_id},
            ).scalar_one()
            == slot_id
        )

    for statement, identifier in (
        ("DELETE FROM schedule_slot WHERE slot_id=:id", slot_id),
        ("DELETE FROM doctor WHERE doctor_id=:id", doctor_id),
        ("DELETE FROM service WHERE service_id=:id", service_id),
        ("DELETE FROM insurance_policy WHERE policy_id=:id", policy_id),
    ):
        _reject(engine, statement, 1451, id=identifier)

    with engine.connect() as connection:
        _upgrade(connection, "003_schedule_appointment")
    with engine.begin() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM appointment")).scalar_one()
            == 2
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM patient WHERE patient_id IN (:a,:b)"),
                {"a": patient_id, "b": other_patient_id},
            ).scalar_one()
            == 2
        )
        assert (
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "003_schedule_appointment"
        )
