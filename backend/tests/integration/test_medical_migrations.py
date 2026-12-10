"""TASK-052 migration behavior on an empty, dedicated MySQL test database."""

import os
from datetime import date, datetime
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 5, 9, 0)
DAY = date(2026, 12, 5)
MEDICAL = {
    "visit",
    "visit_service",
    "lab_result",
    "visit_diagnosis",
    "prescription",
    "medical_document",
    "review",
    "deletion_operation",
}


def upgrade(engine: Engine, revision: str) -> None:
    config = Config("alembic.ini")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)


def insert(engine: Engine, statement: str, **values: object) -> int:
    with engine.begin() as connection:
        return int(connection.execute(text(statement), values).lastrowid)


def reject(engine: Engine, statement: str, code: int, **values: object) -> None:
    with pytest.raises(DBAPIError) as caught:
        with engine.begin() as connection:
            connection.execute(text(statement), values)
    assert caught.value.orig.args[0] == code


@pytest.fixture
def mysql() -> Engine:
    if os.getenv("TASK052_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK052_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
    settings = DatabaseTestSettings()
    engine = create_engine(settings.test_database_url.get_secret_value())
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("TASK-052 test database must be empty")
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


def test_medical_migration_preserves_rows_and_enforces_contract(mysql: Engine) -> None:
    engine = mysql
    upgrade(engine, "005_auth_session")
    patient_user = insert(
        engine,
        (
            "INSERT INTO user_account "
            "(login,password_hash,role) VALUES "
            "('patient052','hash','patient')"
        ),
    )
    doctor_user = insert(
        engine,
        (
            "INSERT INTO user_account "
            "(login,password_hash,role) VALUES "
            "('doctor052','hash','doctor')"
        ),
    )
    patient = insert(
        engine,
        (
            "INSERT INTO patient (user_id,patient_number,f"
            "ull_name,birth_date) VALUES "
            "(:user,'000052','Учебный пациент',:day)"
        ),
        user=patient_user,
        day=DAY,
    )
    doctor = insert(
        engine,
        (
            "INSERT INTO doctor (user_id,full_name,positio"
            "n,specialty) VALUES (:user,'Учебный "
            "врач','Врач','Терапия')"
        ),
        user=doctor_user,
    )
    policy = insert(
        engine,
        (
            "INSERT INTO insurance_policy "
            "(patient_id,policy_type,policy_number,insurer"
            "_name) VALUES (:patient,'oms','052','Учебный "
            "страховщик')"
        ),
        patient=patient,
    )
    service = insert(
        engine,
        (
            "INSERT INTO service (code,name,kind) VALUES "
            "('CONSULT052','Учебная "
            "консультация','consultation')"
        ),
    )
    slot = insert(
        engine,
        (
            "INSERT INTO schedule_slot "
            "(doctor_id,starts_at,ends_at) VALUES "
            "(:doctor,:start,:end)"
        ),
        doctor=doctor,
        start=NOW,
        end=datetime(2026, 12, 5, 9, 30),
    )
    appointment = insert(
        engine,
        (
            "INSERT INTO appointment "
            "(patient_id,slot_id,service_id,policy_id,requ"
            "est_id,booking_source,created_at) VALUES "
            "(:patient,:slot,:service,:policy,'request052'"
            ",'patient',:now)"
        ),
        patient=patient,
        slot=slot,
        service=service,
        policy=policy,
        now=NOW,
    )
    consent = insert(
        engine,
        (
            "INSERT INTO consent_form "
            "(document_number,version,title,document_ref,e"
            "ffective_from,is_required) VALUES "
            "('DOC052','v1','Учебный "
            "документ','sha256:052',:day,1)"
        ),
        day=DAY,
    )
    session = insert(
        engine,
        (
            "INSERT INTO auth_session "
            "(user_id,token_hash,created_at,expires_at) "
            "VALUES (:user,'sha052',:start,:end)"
        ),
        user=patient_user,
        start=NOW,
        end=datetime(2026, 12, 5, 9, 30),
    )

    upgrade(engine, "006_medical_history")
    assert MEDICAL <= set(inspect(engine).get_table_names())
    with engine.begin() as connection:
        assert (
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "006_medical_history"
        )
        assert (
            connection.execute(
                text("SELECT patient_number FROM patient WHERE patient_id=:id"),
                {"id": patient},
            ).scalar_one()
            == "000052"
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM appointment WHERE appointment_id=:id"),
                {"id": appointment},
            ).scalar_one()
            == 1
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM consent_form WHERE consent_form_id=:id"),
                {"id": consent},
            ).scalar_one()
            == 1
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM auth_session WHERE session_id=:id"),
                {"id": session},
            ).scalar_one()
            == 1
        )
    upgrade(engine, "006_medical_history")

    visit = insert(
        engine,
        (
            "INSERT INTO visit (appointment_id,actual_star"
            "ted_at) VALUES (:appointment,:now)"
        ),
        appointment=appointment,
        now=NOW,
    )
    reject(
        engine,
        (
            "INSERT INTO visit (appointment_id,actual_star"
            "ted_at) VALUES (:appointment,:now)"
        ),
        1062,
        appointment=appointment,
        now=NOW,
    )
    performed = insert(
        engine,
        (
            "INSERT INTO visit_service "
            "(visit_id,service_id,performed_at) VALUES "
            "(:visit,:service,:now)"
        ),
        visit=visit,
        service=service,
        now=NOW,
    )
    repeated = insert(
        engine,
        (
            "INSERT INTO visit_service "
            "(visit_id,service_id,performed_at) VALUES "
            "(:visit,:service,:now)"
        ),
        visit=visit,
        service=service,
        now=NOW,
    )
    assert repeated != performed
    reject(
        engine,
        (
            "INSERT INTO visit_service "
            "(visit_id,service_id,performed_at) VALUES "
            "(999999,:service,:now)"
        ),
        1452,
        service=service,
        now=NOW,
    )
    result = insert(
        engine,
        (
            "INSERT INTO lab_result "
            "(visit_service_id,analyte_code,result_value,r"
            "esult_unit,collected_on,recorded_at) VALUES "
            "(:performed,'HB',:value,'g/L',:day,:now)"
        ),
        performed=performed,
        value=Decimal("0.12345678"),
        day=DAY,
        now=NOW,
    )
    with engine.begin() as connection:
        value = connection.execute(
            text("SELECT result_value FROM lab_result WHERE result_id=:id"),
            {"id": result},
        ).scalar_one()
    assert value == Decimal("0.12345678")
    reject(
        engine,
        (
            "INSERT INTO lab_result "
            "(visit_service_id,analyte_code,result_value,r"
            "esult_unit,collected_on,recorded_at) VALUES "
            "(:performed,'HB',1,'g/L',:day,:now)"
        ),
        1062,
        performed=performed,
        day=DAY,
        now=NOW,
    )
    insert(
        engine,
        (
            "INSERT INTO lab_result "
            "(visit_service_id,analyte_code,result_value,r"
            "esult_unit,collected_on,recorded_at) VALUES "
            "(:performed,'HB',1,'g/L',:day,:now)"
        ),
        performed=repeated,
        day=DAY,
        now=NOW,
    )
    reject(
        engine,
        (
            "INSERT INTO lab_result "
            "(visit_service_id,analyte_code,result_value,r"
            "esult_unit,collected_on,recorded_at) VALUES "
            "(999999,'HB',1,'g/L',:day,:now)"
        ),
        1452,
        day=DAY,
        now=NOW,
    )
    insert(
        engine,
        (
            "INSERT INTO visit_diagnosis "
            "(visit_id,diagnosis_text,is_primary) VALUES "
            "(:visit,'Учебный диагноз',1)"
        ),
        visit=visit,
    )
    reject(
        engine,
        (
            "INSERT INTO visit_diagnosis "
            "(visit_id,diagnosis_text,is_primary) VALUES "
            "(:visit,'Другой основной',1)"
        ),
        1062,
        visit=visit,
    )
    insert(
        engine,
        (
            "INSERT INTO visit_diagnosis "
            "(visit_id,diagnosis_text,is_primary) VALUES "
            "(:visit,'Дополнительный',0)"
        ),
        visit=visit,
    )
    insert(
        engine,
        (
            "INSERT INTO prescription "
            "(visit_id,medication_name,dosage,frequency) "
            "VALUES (:visit,'Учебное средство','1','1 "
            "раз')"
        ),
        visit=visit,
    )
    first_doc = insert(
        engine,
        (
            "INSERT INTO medical_document "
            "(visit_id,kind,status,signature_ref) VALUES "
            "(:visit,'extract','draft',NULL)"
        ),
        visit=visit,
    )
    issued_sql = (
        "INSERT INTO medical_document "
        "(visit_id,author_doctor_id,kind,status,document_number,issued_at,file_ref) "
        "VALUES (:visit,:doctor,'extract','issued',:number,:now,:file)"
    )
    for blank in ("", " \t\n"):
        reject(
            engine,
            issued_sql,
            3819,
            visit=visit,
            doctor=doctor,
            number=blank,
            now=NOW,
            file="file-ref",
        )
        reject(
            engine,
            issued_sql,
            3819,
            visit=visit,
            doctor=doctor,
            number="DOC-052",
            now=NOW,
            file=blank,
        )
    insert(
        engine,
        issued_sql,
        visit=visit,
        doctor=doctor,
        number="DOC-052",
        now=NOW,
        file="file-ref",
    )
    next_doc = insert(
        engine,
        (
            "INSERT INTO medical_document "
            "(visit_id,supersedes_id,kind,status) VALUES "
            "(:visit,:previous,'extract','draft')"
        ),
        visit=visit,
        previous=first_doc,
    )
    reject(
        engine,
        (
            "INSERT INTO medical_document "
            "(visit_id,supersedes_id,kind,status) VALUES "
            "(:visit,:previous,'extract','draft')"
        ),
        1062,
        visit=visit,
        previous=first_doc,
    )
    reject(
        engine,
        "UPDATE medical_document SET supersedes_id=:id WHERE document_id=:id",
        1644,
        id=next_doc,
    )
    reject(
        engine,
        "INSERT INTO medical_document (document_id,visit_id,supersedes_id,kind,status) "
        "VALUES (999,:visit,999,'extract','draft')",
        1644,
        visit=visit,
    )
    reject(
        engine,
        (
            "INSERT INTO medical_document "
            "(visit_id,supersedes_id,kind,status) VALUES "
            "(:visit,:previous,'referral','draft')"
        ),
        1452,
        visit=visit,
        previous=next_doc,
    )
    review = insert(
        engine,
        (
            "INSERT INTO review (visit_id,text,rating,crea"
            "ted_at) VALUES (:visit,'Учебный "
            "отзыв',5,:now)"
        ),
        visit=visit,
        now=NOW,
    )
    reject(
        engine,
        "INSERT INTO review (visit_id,text,created_at) VALUES (:visit,'Дубликат',:now)",
        1062,
        visit=visit,
        now=NOW,
    )
    reject(engine, "DELETE FROM visit WHERE visit_id=:id", 1451, id=visit)
    reject(
        engine,
        "DELETE FROM visit_service WHERE visit_service_id=:id",
        1451,
        id=performed,
    )

    snapshot = (
        '[{"review_id":'
        + str(review)
        + ',"padding":"'
        + "a" * 1300
        + '","marker":"tail"}]'
    )
    insert(
        engine,
        (
            "INSERT INTO deletion_operation "
            "(operation_key,selected_set,file_refs,status,"
            "created_at,updated_at) VALUES "
            "('op052',:selected,:files,'prepared',:now,:no"
            "w)"
        ),
        selected=snapshot,
        files='["file-ref"]',
        now=NOW,
    )
    reject(
        engine,
        (
            "UPDATE deletion_operation SET "
            "selected_set=:changed WHERE "
            "operation_key='op052'"
        ),
        1644,
        changed=snapshot.replace("tail", "changed"),
    )
    reject(
        engine,
        "UPDATE deletion_operation SET file_refs=:changed WHERE operation_key='op052'",
        1644,
        changed='["changed"]',
    )
    reject(engine, "DELETE FROM deletion_operation WHERE operation_key='op052'", 1644)
    reject(
        engine,
        "UPDATE deletion_operation SET status='FAILED' WHERE operation_key='op052'",
        3819,
    )
    reject(
        engine,
        "UPDATE deletion_operation SET status='failed' WHERE operation_key='op052'",
        3819,
    )
    reject(
        engine,
        "UPDATE deletion_operation SET status='failed',error_message=:error "
        "WHERE operation_key='op052'",
        3819,
        error="\t\n ",
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                (
                    "UPDATE deletion_operation SET "
                    "status='failed',error_message='Учебная "
                    "ошибка',updated_at=:now WHERE "
                    "operation_key='op052'"
                )
            ),
            {"now": NOW},
        )
        connection.execute(
            text("DELETE FROM review WHERE review_id=:id"), {"id": review}
        )
        assert (
            connection.execute(
                text(
                    "SELECT status FROM deletion_operation WHERE operation_key='op052'"
                )
            ).scalar_one()
            == "failed"
        )
