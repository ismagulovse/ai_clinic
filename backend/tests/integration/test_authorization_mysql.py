"""Authorization joins against a disposable, empty MySQL test database."""

import os
from datetime import date, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from clinic_api.modules.access.authorization import (
    AccessDenied,
    ResourceRef,
    StorageUnavailable,
    require_access,
)
from clinic_api.modules.access.models import AdminProfile, Doctor, Patient, UserAccount
from clinic_api.modules.access.sessions import Principal
from clinic_api.modules.medical_records.models import MedicalDocument, Visit
from clinic_api.modules.scheduling.models import (
    Appointment,
    InsurancePolicy,
    ScheduleSlot,
    Service,
)
from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 10, 9)


@pytest.fixture
def mysql():
    if os.getenv("TASK009_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK009_DEDICATED_TEST_DB=1 for a disposable empty *_test DB")
    engine = create_engine(DatabaseTestSettings().test_database_url.get_secret_value())
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("TASK-009 test DB must be empty")
    config = Config("alembic.ini")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield engine
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in reversed(inspect(engine).get_table_names()):
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def seed(db):
    users = [
        UserAccount(login=f"synthetic009-{n}", password_hash="hash", role=role)
        for n, role in enumerate(("patient", "doctor", "doctor", "admin", "patient"))
    ]
    db.add_all(users)
    db.flush()
    patient = Patient(
        user_id=users[0].user_id,
        patient_number="S009A",
        full_name="Patient A",
        birth_date=date(1990, 1, 1),
    )
    other_patient = Patient(
        user_id=users[4].user_id,
        patient_number="S009B",
        full_name="Patient B",
        birth_date=date(1991, 1, 1),
    )
    doctor = Doctor(
        user_id=users[1].user_id,
        full_name="Doctor A",
        position="doctor",
        specialty="general",
    )
    other_doctor = Doctor(
        user_id=users[2].user_id,
        full_name="Doctor B",
        position="doctor",
        specialty="general",
    )
    db.add_all(
        [
            patient,
            other_patient,
            doctor,
            other_doctor,
            AdminProfile(user_id=users[3].user_id, full_name="Admin", position="admin"),
        ]
    )
    db.flush()
    policy = InsurancePolicy(
        patient_id=patient.patient_id,
        policy_type="oms",
        policy_number="P009",
        insurer_name="Synthetic",
        check_status="active",
    )
    service = Service(code="S009", name="Consultation", kind="consultation")
    slots = [
        ScheduleSlot(
            doctor_id=doctor.doctor_id,
            starts_at=NOW + timedelta(days=i),
            ends_at=NOW + timedelta(days=i, hours=1),
        )
        for i in range(3)
    ]
    db.add_all([policy, service, *slots])
    db.flush()
    appointments = [
        Appointment(
            patient_id=patient.patient_id,
            slot_id=slot.slot_id,
            service_id=service.service_id,
            policy_id=policy.policy_id,
            request_id=f"REQ009-{i}",
            status=status,
            booking_source=source,
            created_at=NOW,
            late_notice_at=NOW if i == 1 else None,
        )
        for i, (slot, status, source) in enumerate(
            zip(
                slots,
                ("completed", "booked", "no_show"),
                ("patient", "live_queue", "live_queue"),
                strict=True,
            )
        )
    ]
    db.add_all(appointments)
    db.flush()
    visit = Visit(appointment_id=appointments[0].appointment_id, actual_started_at=NOW)
    db.add(visit)
    db.flush()
    issued = MedicalDocument(
        visit_id=visit.visit_id,
        author_doctor_id=doctor.doctor_id,
        kind="extract",
        status="issued",
        document_number="D009",
        issued_at=NOW,
        file_ref="private/D009.pdf",
    )
    draft = MedicalDocument(visit_id=visit.visit_id, kind="referral", status="draft")
    db.add_all([issued, draft])
    db.flush()
    return users, patient, appointments, visit, issued, draft


def test_authorization_matrix_and_live_changes(mysql):
    with Session(mysql) as db, db.begin():
        users, patient, appointments, visit, issued, draft = seed(db)
        ids = [u.user_id for u in users]
        patient_id, visit_id = patient.patient_id, visit.visit_id
        issued_id, draft_id = issued.document_id, draft.document_id
        appointment_ids = [a.appointment_id for a in appointments]

    def check(user_index, action, kind, resource_id):
        role = ("patient", "doctor", "doctor", "admin", "patient")[user_index]
        with Session(mysql) as db:
            require_access(
                db,
                Principal(1, ids[user_index], role, False),
                action,
                ResourceRef(kind, resource_id),
            )

    def denied(user_index, action, kind, resource_id, code="not_found"):
        with pytest.raises(AccessDenied) as caught:
            check(user_index, action, kind, resource_id)
        assert caught.value.code == code

    check(0, "read_card", "patient", patient_id)
    check(3, "read_card", "patient", patient_id)
    denied(4, "read_card", "patient", patient_id)
    check(0, "read_visit", "visit", visit_id)
    check(1, "read_visit", "visit", visit_id)  # second active booking
    denied(2, "read_visit", "visit", visit_id)
    check(3, "read_visit", "visit", visit_id)
    check(0, "read_document", "document", issued_id)
    check(1, "read_document", "document", issued_id)
    check(3, "read_document", "document", issued_id)
    for index in (0, 1, 3):
        denied(index, "read_document", "document", draft_id)
        denied(index, "read_document", "document", 987654321)
    denied(1, "write_diagnosis", "visit", visit_id)
    denied(3, "write_diagnosis", "visit", visit_id)
    with Session(mysql) as db, db.begin():
        db.get(Appointment, appointment_ids[0]).status = "confirmed"
    for action in ("write_diagnosis", "write_prescription", "issue_document"):
        check(1, action, "visit", visit_id)
        denied(2, action, "visit", visit_id)
    with Session(mysql) as db, db.begin():
        db.get(Appointment, appointment_ids[0]).status = "completed"
    check(1, "start_visit", "appointment", appointment_ids[1])
    denied(1, "start_visit", "appointment", appointment_ids[2])
    check(0, "sign_consents", "patient", patient_id)
    denied(1, "sign_consents", "patient", patient_id, "forbidden")
    check(3, "manage_staff", "staff_collection", None)
    denied(1, "manage_schedule", "schedule_collection", None, "forbidden")

    with Session(mysql) as db, db.begin():
        db.get(Appointment, appointment_ids[1]).status = "cancelled"
    denied(1, "read_visit", "visit", visit_id)
    with Session(mysql) as db, db.begin():
        db.get(UserAccount, ids[1]).role = "admin"
    denied(1, "read_card", "patient", patient_id, "forbidden")
    with Session(mysql) as db, db.begin():
        db.get(UserAccount, ids[0]).is_active = False
    denied(0, "read_card", "patient", patient_id, "forbidden")


@pytest.mark.integration_down
def test_stopped_mysql_fails_closed():
    if os.getenv("TASK009_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK009_DEDICATED_TEST_DB=1")
    engine = create_engine(
        DatabaseTestSettings().test_database_url.get_secret_value(),
        connect_args={"connect_timeout": 2},
    )
    try:
        with Session(engine) as db, pytest.raises(StorageUnavailable):
            require_access(
                db,
                Principal(1, 1, "patient", False),
                "read_card",
                ResourceRef("patient", 1),
            )
    finally:
        engine.dispose()
