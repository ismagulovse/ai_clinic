"""TASK-039-CORE on a disposable MySQL database after migration 006."""

import os
from datetime import date, datetime

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import DBAPIError

from clinic_api.main import create_app
from clinic_api.modules.access.consents.seed import seed_consents
from clinic_api.modules.scheduling.catalog import (
    SERVICES,
    ServiceSeedConflict,
    seed_services,
)
from clinic_api.modules.scheduling.models import Service
from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 5, 9, 0)


@pytest.fixture
def mysql():
    if os.getenv("TASK039_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK039_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
    url = DatabaseTestSettings().test_database_url.get_secret_value()
    engine = create_engine(url)
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("TASK-039 test database must be empty")
    config = Config("alembic.ini")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield engine
    finally:
        with engine.begin() as connection:
            for trigger in (
                "trg_deletion_operation_no_delete",
                "trg_deletion_operation_immutable_update",
                "trg_medical_document_not_self_insert",
                "trg_medical_document_not_self_update",
            ):
                connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger}")
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in inspect(engine).get_table_names():
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def _seed(connection):
    seed_consents(connection)
    seed_services(connection)


def test_repeat_seed_public_catalog_and_historical_foreign_keys(mysql):
    with mysql.begin() as connection:
        _seed(connection)
        first = connection.execute(
            select(
                Service.service_id,
                Service.code,
                Service.name,
                Service.kind,
                Service.default_analyte_code,
            ).order_by(Service.code)
        ).all()
        consent_count = connection.execute(
            text("SELECT COUNT(*) FROM consent_form")
        ).scalar_one()
    with mysql.begin() as connection:
        _seed(connection)
        second = connection.execute(
            select(
                Service.service_id,
                Service.code,
                Service.name,
                Service.kind,
                Service.default_analyte_code,
            ).order_by(Service.code)
        ).all()
        assert (
            connection.execute(text("SELECT COUNT(*) FROM consent_form")).scalar_one()
            == consent_count
            == 3
        )
    assert first == second
    assert [
        (row.code, row.name, row.kind, row.default_analyte_code) for row in first
    ] == sorted(SERVICES)

    app = create_app()
    app.state.engine.dispose()
    app.state.engine = mysql
    with TestClient(app) as client:
        response = client.get("/api/scheduling/services")
    assert response.status_code == 200
    assert response.json() == [
        {"code": code, "name": name, "kind": kind, "default_analyte_code": analyte}
        for code, name, kind, analyte in sorted(SERVICES)
    ]

    with mysql.begin() as connection:
        patient_user = connection.execute(
            text(
                "INSERT INTO user_account (login,password_hash,role) "
                "VALUES ('patient039','hash','patient')"
            )
        ).lastrowid
        doctor_user = connection.execute(
            text(
                "INSERT INTO user_account (login,password_hash,role) "
                "VALUES ('doctor039','hash','doctor')"
            )
        ).lastrowid
        patient = connection.execute(
            text(
                "INSERT INTO patient (user_id,patient_number,full_name,birth_date) "
                "VALUES (:user,'000039','Учебный пациент',:day)"
            ),
            {"user": patient_user, "day": date(2000, 1, 1)},
        ).lastrowid
        doctor = connection.execute(
            text(
                "INSERT INTO doctor (user_id,full_name,position,specialty) "
                "VALUES (:user,'Учебный врач','Врач','Терапия')"
            ),
            {"user": doctor_user},
        ).lastrowid
        policy = connection.execute(
            text(
                "INSERT INTO insurance_policy "
                "(patient_id,policy_type,policy_number,insurer_name) "
                "VALUES (:patient,'oms','039','Учебный страховщик')"
            ),
            {"patient": patient},
        ).lastrowid
        slot = connection.execute(
            text(
                "INSERT INTO schedule_slot (doctor_id,starts_at,ends_at) "
                "VALUES (:doctor,:start,:end)"
            ),
            {"doctor": doctor, "start": NOW, "end": datetime(2026, 12, 5, 9, 30)},
        ).lastrowid
        service_id = next(row.service_id for row in first if row.code == "HB")
        appointment = connection.execute(
            text(
                "INSERT INTO appointment "
                "(patient_id,slot_id,service_id,policy_id,request_id,"
                "booking_source,created_at) "
                "VALUES (:patient,:slot,:service,:policy,'request039','patient',:now)"
            ),
            {
                "patient": patient,
                "slot": slot,
                "service": service_id,
                "policy": policy,
                "now": NOW,
            },
        ).lastrowid
        visit = connection.execute(
            text(
                "INSERT INTO visit (appointment_id,actual_started_at) "
                "VALUES (:appointment,:now)"
            ),
            {"appointment": appointment, "now": NOW},
        ).lastrowid
        performed_service_id = next(
            row.service_id for row in first if row.code == "GLU"
        )
        visit_service = connection.execute(
            text(
                "INSERT INTO visit_service (visit_id,service_id,performed_at) "
                "VALUES (:visit,:service,:now)"
            ),
            {"visit": visit, "service": performed_service_id, "now": NOW},
        ).lastrowid

    for used_service_id in (service_id, performed_service_id):
        with pytest.raises(DBAPIError):
            with mysql.begin() as connection:
                connection.execute(
                    text("DELETE FROM service WHERE service_id=:id"),
                    {"id": used_service_id},
                )
    with mysql.connect() as connection:
        assert (
            connection.execute(
                text("SELECT service_id FROM appointment WHERE appointment_id=:id"),
                {"id": appointment},
            ).scalar_one()
            == service_id
        )
        assert (
            connection.execute(
                text("SELECT service_id FROM visit_service WHERE visit_service_id=:id"),
                {"id": visit_service},
            ).scalar_one()
            == performed_service_id
        )


def test_conflict_rolls_back_consents_and_partial_services(mysql):
    with mysql.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO service (code,name,kind,default_analyte_code) "
                "VALUES ('HB','Conflicting name','analysis','HB')"
            )
        )
    with pytest.raises(ServiceSeedConflict):
        with mysql.begin() as connection:
            _seed(connection)
    with mysql.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM consent_form")).scalar_one()
            == 0
        )
        assert connection.execute(text("SELECT code FROM service")).scalars().all() == [
            "HB"
        ]
