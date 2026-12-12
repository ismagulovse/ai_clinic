"""Own the patient's consent evidence and reusable current-set check."""

from dataclasses import dataclass
from datetime import date
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import AuthError
from clinic_api.modules.access.consents.catalog import ACT_NUMBERS
from clinic_api.modules.access.consents.service import (
    ConsentDocument,
    current_documents,
)
from clinic_api.modules.access.models import ConsentForm, Patient, PatientConsent
from clinic_api.modules.access.sessions import Principal, utc_now


@dataclass(frozen=True)
class ConsentCheck:
    complete: bool
    missing: tuple[ConsentDocument, ...]


class ConsentsIncomplete(Exception):
    def __init__(self, missing: tuple[ConsentDocument, ...]):
        self.missing = missing


class ConsentDocumentsChanged(Exception):
    pass


def own_patient_id(db: Session, principal: Principal, *, lock: bool = False) -> int:
    if principal.role != "patient":
        raise AuthError(403, "consent_patient_required", "Требуется профиль пациента")
    query = select(Patient).where(Patient.user_id == principal.user_id)
    if lock:
        query = query.with_for_update()
    patient = db.scalar(query)
    if patient is None or patient.archived_at is not None:
        raise AuthError(403, "consent_patient_required", "Требуется профиль пациента")
    return patient.patient_id


def check_required_consents(
    db: Session, patient_id: int, clinic_date: date
) -> ConsentCheck:
    documents = current_documents(db, clinic_date)
    signed = set(
        db.scalars(
            select(PatientConsent.consent_form_id).where(
                PatientConsent.patient_id == patient_id,
                PatientConsent.consent_form_id.in_([item.id for item in documents]),
            )
        ).all()
    )
    missing = tuple(item for item in documents if item.id not in signed)
    return ConsentCheck(complete=not missing, missing=missing)


def sign_current_consents(
    db: Session, patient_id: int, clinic_date: date, document_ids: list[int]
) -> list[int]:
    # The patient lock serializes retries for one subject in MySQL.
    # Lock the numbered catalogue ranges before selecting the effective set.
    # MySQL's repeatable-read next-key locks prevent a concurrent revision
    # from appearing between validation and commit.
    db.execute(
        select(ConsentForm.consent_form_id)
        .where(ConsentForm.document_number.in_(ACT_NUMBERS))
        .with_for_update()
    ).all()
    documents = current_documents(db, clinic_date)
    current_ids = [item.id for item in documents]
    received = set(document_ids)
    if not received.issubset(set(current_ids)):
        raise ConsentDocumentsChanged
    if len(received) != len(current_ids):
        raise ConsentsIncomplete(
            tuple(item for item in documents if item.id not in received)
        )
    existing = set(
        db.scalars(
            select(PatientConsent.consent_form_id).where(
                PatientConsent.patient_id == patient_id,
                PatientConsent.consent_form_id.in_(current_ids),
            )
        ).all()
    )
    now = utc_now()
    evidence = f"consent-event:{uuid4()}"
    for document_id in current_ids:
        if document_id not in existing:
            db.add(
                PatientConsent(
                    patient_id=patient_id,
                    consent_form_id=document_id,
                    signed_at=now,
                    signing_method="authenticated_checkbox",
                    evidence_ref=evidence,
                )
            )
    db.flush()
    return current_ids
