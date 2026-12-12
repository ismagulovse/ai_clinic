"""Read-only, deny-by-default resource authorization for full sessions."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import collate, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import AdminProfile, Doctor, Patient, UserAccount
from clinic_api.modules.access.sessions import Principal
from clinic_api.modules.medical_records.models import MedicalDocument, Visit
from clinic_api.modules.scheduling.models import Appointment, ScheduleSlot

AccessAction = Literal[
    "read_card",
    "read_visit",
    "read_document",
    "write_diagnosis",
    "write_prescription",
    "issue_document",
    "start_visit",
    "sign_consents",
    "manage_staff",
    "manage_schedule",
    "read_policy",
    "manage_policy",
    "admin_read_card",
    "upload_lab_file",
]
ResourceKind = Literal[
    "patient",
    "visit",
    "document",
    "appointment",
    "staff_collection",
    "schedule_collection",
    "policy_collection",
    "admin_card_collection",
    "import_collection",
]


@dataclass(frozen=True)
class ResourceRef:
    kind: ResourceKind
    id: int | None


class AccessDenied(Exception):
    def __init__(self, code: Literal["forbidden", "not_found"]):
        self.code = code
        super().__init__(code)


class StorageUnavailable(Exception):
    pass


_PAIRS = {
    ("patient", "read_card"),
    ("patient", "sign_consents"),
    ("visit", "read_visit"),
    ("visit", "write_diagnosis"),
    ("visit", "write_prescription"),
    ("visit", "issue_document"),
    ("document", "read_document"),
    ("appointment", "start_visit"),
    ("staff_collection", "manage_staff"),
    ("schedule_collection", "manage_schedule"),
    ("policy_collection", "read_policy"),
    ("policy_collection", "manage_policy"),
    ("admin_card_collection", "admin_read_card"),
    ("patient", "admin_read_card"),
    ("import_collection", "upload_lab_file"),
}
_ACTIVE = ("booked", "confirmed")
_WRITE = {"write_diagnosis", "write_prescription", "issue_document"}


def require_access(
    db: Session,
    principal: Principal | None,
    action: AccessAction,
    resource: ResourceRef,
) -> None:
    """Raise a typed refusal unless the current database state permits the action."""
    if principal is None or (resource.kind, action) not in _PAIRS:
        raise AccessDenied("forbidden")
    collection = resource.kind in {
        "staff_collection",
        "schedule_collection",
        "policy_collection",
        "admin_card_collection",
        "import_collection",
    }
    if (resource.id is None) != collection or (
        resource.id is not None and (type(resource.id) is not int or resource.id <= 0)
    ):
        raise AccessDenied("forbidden")
    try:
        _require_access(db, principal, action, resource)
    except SQLAlchemyError as exc:
        raise StorageUnavailable() from exc


def _require_access(
    db: Session, principal: Principal, action: str, resource: ResourceRef
) -> None:
    account = db.get(UserAccount, principal.user_id, populate_existing=True)
    if (
        account is None
        or not account.is_active
        or account.must_change_initial_password
        or principal.must_change_initial_password
        or account.role != principal.role
    ):
        raise AccessDenied("forbidden")
    role = account.role
    profile_model = {"patient": Patient, "doctor": Doctor, "admin": AdminProfile}.get(
        role
    )
    if profile_model is None:
        raise AccessDenied("forbidden")
    profile = db.scalar(
        select(profile_model)
        .where(profile_model.user_id == account.user_id)
        .execution_options(populate_existing=True)
    )
    if profile is None or (
        role in {"patient", "doctor"} and profile.archived_at is not None
    ):
        raise AccessDenied("forbidden")
    if resource.kind.endswith("collection"):
        if resource.kind == "policy_collection":
            if role != "patient":
                raise AccessDenied("forbidden")
            return
        if role != "admin":
            raise AccessDenied("forbidden")
        return

    patient_id = None
    owner_doctor_id = None
    status = None
    if resource.kind == "patient":
        patient = db.get(Patient, resource.id)
        if patient is not None:
            patient_id = patient.patient_id
    elif resource.kind == "appointment":
        row = db.execute(
            select(Appointment.patient_id, ScheduleSlot.doctor_id, Appointment.status)
            .join(ScheduleSlot, Appointment.slot_id == ScheduleSlot.slot_id)
            .where(Appointment.appointment_id == resource.id)
        ).one_or_none()
        if row:
            patient_id, owner_doctor_id, status = row
    elif resource.kind in {"visit", "document"}:
        query = (
            select(Appointment.patient_id, ScheduleSlot.doctor_id, Appointment.status)
            .select_from(Visit)
            .join(Appointment, Visit.appointment_id == Appointment.appointment_id)
            .join(ScheduleSlot, Appointment.slot_id == ScheduleSlot.slot_id)
        )
        if resource.kind == "document":
            query = query.join(
                MedicalDocument, MedicalDocument.visit_id == Visit.visit_id
            ).where(
                MedicalDocument.document_id == resource.id,
                collate(MedicalDocument.status, "utf8mb4_bin") == "issued",
            )
        else:
            query = query.where(Visit.visit_id == resource.id)
        row = db.execute(query).one_or_none()
        if row:
            patient_id, owner_doctor_id, status = row
    if patient_id is None:
        raise AccessDenied("not_found")
    if action == "admin_read_card":
        if role != "admin":
            raise AccessDenied("forbidden")
        return
    if action in _WRITE or action == "start_visit":
        if (
            role != "doctor"
            or owner_doctor_id != profile.doctor_id
            or status not in _ACTIVE
        ):
            raise AccessDenied("not_found")
        return
    if action == "sign_consents" and role != "patient":
        raise AccessDenied("forbidden")
    if role == "admin":
        return
    if role == "patient":
        if profile.patient_id != patient_id:
            raise AccessDenied("not_found")
        return
    if action == "sign_consents":
        raise AccessDenied("forbidden")
    linked = db.scalar(
        select(Appointment.appointment_id)
        .join(ScheduleSlot, Appointment.slot_id == ScheduleSlot.slot_id)
        .where(
            Appointment.patient_id == patient_id,
            ScheduleSlot.doctor_id == profile.doctor_id,
            collate(Appointment.status, "utf8mb4_bin").in_(_ACTIVE),
        )
        .limit(1)
    )
    if linked is None:
        raise AccessDenied("not_found")
