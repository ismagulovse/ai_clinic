"""TASK-053 constraints on an empty dedicated MySQL database."""

import os
from datetime import date, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 5, 9)


def upgrade(engine: Engine, revision: str) -> None:
    config = Config("alembic.ini")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)


def insert(engine: Engine, sql: str, **values: object) -> int:
    with engine.begin() as connection:
        return int(connection.execute(text(sql), values).lastrowid)


def reject(engine: Engine, sql: str, code: int, **values: object) -> None:
    with pytest.raises(DBAPIError) as caught:
        with engine.begin() as connection:
            connection.execute(text(sql), values)
    assert caught.value.orig.args[0] == code


@pytest.fixture
def mysql() -> Engine:
    if os.getenv("TASK053_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK053_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
    settings = DatabaseTestSettings()
    engine = create_engine(settings.test_database_url.get_secret_value())
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("TASK-053 test database must be empty")
    try:
        yield engine
    finally:
        with engine.begin() as connection:
            for name in (
                "trg_deletion_operation_no_delete",
                "trg_deletion_operation_immutable_update",
                "trg_medical_document_not_self_insert",
                "trg_medical_document_not_self_update",
            ):
                connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {name}")
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in inspect(engine).get_table_names():
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def _seed_medical_history(engine: Engine) -> tuple[int, int, int, int, int]:
    uploader = insert(
        engine,
        "INSERT INTO user_account(login,password_hash,role) "
        "VALUES ('uploader053','hash','admin')",
    )
    patient_user = insert(
        engine,
        "INSERT INTO user_account(login,password_hash,role) "
        "VALUES ('patient053','hash','patient')",
    )
    doctor_user = insert(
        engine,
        "INSERT INTO user_account(login,password_hash,role) "
        "VALUES ('doctor053','hash','doctor')",
    )
    patient = insert(
        engine,
        "INSERT INTO patient(user_id,patient_number,full_name,birth_date) "
        "VALUES (:user,'000053','Учебный пациент',:day)",
        user=patient_user,
        day=date(2000, 1, 1),
    )
    doctor = insert(
        engine,
        "INSERT INTO doctor(user_id,full_name,position,specialty) "
        "VALUES (:user,'Учебный врач','Врач','Терапия')",
        user=doctor_user,
    )
    policy = insert(
        engine,
        "INSERT INTO insurance_policy"
        "(patient_id,policy_type,policy_number,insurer_name) "
        "VALUES (:patient,'oms','053','Учебный страховщик')",
        patient=patient,
    )
    service = insert(
        engine,
        "INSERT INTO service(code,name,kind) "
        "VALUES ('LAB053','Учебный анализ','analysis')",
    )
    appointments = []
    results = []
    for n in (1, 2):
        start = NOW + timedelta(days=n)
        slot = insert(
            engine,
            "INSERT INTO schedule_slot(doctor_id,starts_at,ends_at) "
            "VALUES (:doctor,:start,:end)",
            doctor=doctor,
            start=start,
            end=start + timedelta(minutes=30),
        )
        appointment = insert(
            engine,
            "INSERT INTO appointment(patient_id,slot_id,service_id,policy_id,"
            "request_id,booking_source,created_at) "
            "VALUES (:patient,:slot,:service,:policy,:request,'patient',:now)",
            patient=patient,
            slot=slot,
            service=service,
            policy=policy,
            request=f"request053-{n}",
            now=NOW,
        )
        visit = insert(
            engine,
            "INSERT INTO visit(appointment_id,actual_started_at) "
            "VALUES (:appointment,:now)",
            appointment=appointment,
            now=start,
        )
        performed = insert(
            engine,
            "INSERT INTO visit_service(visit_id,service_id,performed_at) "
            "VALUES (:visit,:service,:now)",
            visit=visit,
            service=service,
            now=start,
        )
        result = insert(
            engine,
            "INSERT INTO lab_result(visit_service_id,analyte_code,result_value,"
            "result_unit,collected_on,recorded_at) "
            "VALUES (:performed,:analyte,1.5,'unit',:day,:now)",
            performed=performed,
            analyte=f"A{n}",
            day=start.date(),
            now=start,
        )
        appointments.append(appointment)
        results.append(result)
    return uploader, patient, appointments[0], results[0], results[1]


def test_import_and_notification_migration_contract(mysql: Engine) -> None:
    upgrade(mysql, "006_medical_history")
    uploader, patient, appointment, result1, result2 = _seed_medical_history(mysql)
    with mysql.begin() as connection:
        before = connection.execute(text("SELECT COUNT(*) FROM visit")).scalar_one()
    upgrade(mysql, "head")
    assert {"import_batch", "import_row", "notification"} <= set(
        inspect(mysql).get_table_names()
    )
    with mysql.begin() as connection:
        assert (
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "007_import_notification"
        )
        assert (
            connection.execute(text("SELECT COUNT(*) FROM visit")).scalar_one()
            == before
            == 2
        )
    upgrade(mysql, "head")

    batch_sql = (
        "INSERT INTO import_batch"
        "(uploaded_by,file_name,file_sha256,uploaded_at,status) "
        "VALUES (:user,'lab.csv',:hash,:now,:status)"
    )
    row_sql = (
        "INSERT INTO import_row"
        "(batch_id,`row_number`,raw_payload,status,result_id,error_message) "
        "VALUES (:batch,:number,:payload,:status,:result,:error)"
    )
    same_hash = "a" * 64
    batch1 = insert(
        mysql, batch_sql, user=uploader, hash=same_hash, now=NOW, status="completed"
    )
    batch2 = insert(
        mysql, batch_sql, user=uploader, hash=same_hash, now=NOW, status="completed"
    )
    assert batch1 != batch2
    reject(
        mysql, batch_sql, 1452, user=999999, hash=same_hash, now=NOW, status="pending"
    )
    reject(
        mysql, batch_sql, 3819, user=uploader, hash=same_hash, now=NOW, status="PENDING"
    )
    row1 = insert(
        mysql,
        row_sql,
        batch=batch1,
        number=1,
        payload="{}",
        status="imported",
        result=result1,
        error=None,
    )
    row2 = insert(
        mysql,
        row_sql,
        batch=batch2,
        number=1,
        payload="{}",
        status="duplicate",
        result=result1,
        error=None,
    )
    assert row1 != row2
    reject(
        mysql,
        row_sql,
        1062,
        batch=batch1,
        number=1,
        payload="{}",
        status="pending",
        result=None,
        error=None,
    )
    reject(
        mysql,
        row_sql,
        1452,
        batch=batch1,
        number=3,
        payload="{}",
        status="pending",
        result=999999,
        error=None,
    )
    reject(
        mysql,
        row_sql,
        3819,
        batch=batch1,
        number=3,
        payload="{}",
        status="PENDING",
        result=None,
        error=None,
    )
    reject(
        mysql,
        row_sql,
        3819,
        batch=batch1,
        number=0,
        payload="{}",
        status="pending",
        result=None,
        error=None,
    )
    row3 = insert(
        mysql,
        row_sql,
        batch=batch1,
        number=2,
        payload="{}",
        status="imported",
        result=result2,
        error=None,
    )
    assert row3 != row1
    reject(
        mysql, "DELETE FROM lab_result WHERE result_id=:result", 1451, result=result1
    )
    reject(
        mysql, "DELETE FROM lab_result WHERE result_id=:result", 1451, result=result2
    )
    reject(mysql, "DELETE FROM import_batch WHERE batch_id=:batch", 1451, batch=batch1)
    reject(mysql, "DELETE FROM user_account WHERE user_id=:user", 1451, user=uploader)
    with mysql.begin() as connection:
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM import_row WHERE batch_id=:batch"),
                {"batch": batch1},
            ).scalar_one()
            == 2
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM import_row WHERE result_id=:result"),
                {"result": result1},
            ).scalar_one()
            == 2
        )

    notification_sql = (
        "INSERT INTO notification"
        "(patient_id,appointment_id,result_id,event_key,kind,channel,"
        "recipient_contact,scheduled_at,status,attempt_count,sent_at,last_error) "
        "VALUES (:patient,:appointment,:result,:key,'reminder','sms',:contact,:now,"
        ":status,:attempts,:sent,:error)"
    )
    base = dict(
        patient=patient,
        appointment=appointment,
        result=None,
        key="Event053",
        contact="+70000000000",
        now=NOW,
        status="pending",
        attempts=0,
        sent=None,
        error=None,
    )
    insert(mysql, notification_sql, **base)
    reject(mysql, notification_sql, 1062, **base)
    insert(mysql, notification_sql, **(base | {"key": "event053"}))
    reject(mysql, notification_sql, 3819, **(base | {"key": "both", "result": result1}))
    reject(
        mysql,
        notification_sql,
        3819,
        **(base | {"key": "neither", "appointment": None}),
    )
    reject(
        mysql, notification_sql, 3819, **(base | {"key": "negative", "attempts": -1})
    )
    reject(mysql, notification_sql, 3819, **(base | {"key": "SENT", "status": "SENT"}))
    reject(
        mysql,
        notification_sql,
        3819,
        **(base | {"key": "sent-without-time", "status": "sent"}),
    )
    reject(
        mysql,
        notification_sql,
        1452,
        **(base | {"key": "missing-result", "appointment": None, "result": 999999}),
    )
    failed = insert(
        mysql,
        notification_sql,
        **(
            base
            | {
                "key": "no-phone",
                "appointment": None,
                "result": result1,
                "contact": None,
                "status": "failed",
                "error": "Не указан телефон",
            }
        ),
    )
    insert(
        mysql,
        notification_sql,
        **(
            base
            | {
                "key": "sent",
                "appointment": None,
                "result": result2,
                "status": "sent",
                "attempts": 1,
                "sent": NOW,
            }
        ),
    )
    with mysql.begin() as connection:
        assert connection.execute(
            text(
                "SELECT recipient_contact,status,attempt_count,sent_at,last_error "
                "FROM notification WHERE notification_id=:id"
            ),
            {"id": failed},
        ).one() == (None, "failed", 0, None, "Не указан телефон")
    reject(
        mysql, "DELETE FROM patient WHERE patient_id=:patient", 1451, patient=patient
    )
