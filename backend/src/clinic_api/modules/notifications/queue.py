"""Add durable notification jobs inside the caller's transaction."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import Patient
from clinic_api.modules.medical_records.models import LabResult, Visit, VisitService
from clinic_api.modules.notifications.models import Notification
from clinic_api.modules.scheduling.models import Appointment


class InvalidNotification(Exception):
    """The subject or recipient is missing or inconsistent."""


class NotificationEventConflict(Exception):
    """An event key was already used for a different event."""


def _same_event(
    job: Notification,
    *,
    patient_id: int,
    appointment_id: int | None,
    result_id: int | None,
    kind: str,
    scheduled_at: datetime,
) -> bool:
    return (
        job.patient_id == patient_id
        and job.appointment_id == appointment_id
        and job.result_id == result_id
        and job.kind == kind
        and job.channel == "sms"
        and job.scheduled_at == scheduled_at
    )


def _owner_id(
    db: Session, appointment_id: int | None, result_id: int | None
) -> int | None:
    if appointment_id is not None:
        return db.scalar(
            select(Appointment.patient_id).where(
                Appointment.appointment_id == appointment_id
            )
        )
    return db.scalar(
        select(Appointment.patient_id)
        .join(Visit, Visit.appointment_id == Appointment.appointment_id)
        .join(VisitService, VisitService.visit_id == Visit.visit_id)
        .join(LabResult, LabResult.visit_service_id == VisitService.visit_service_id)
        .where(LabResult.result_id == result_id)
    )


def enqueue_notification(
    db: Session,
    *,
    event_key: str,
    patient_id: int,
    appointment_id: int | None = None,
    result_id: int | None = None,
    kind: str,
    scheduled_at_utc: datetime,
) -> Notification:
    """Flush one job, leaving commit or rollback to the calling operation."""
    if not db.in_transaction():
        raise InvalidNotification("A caller-owned transaction is required")
    if (appointment_id is None) == (result_id is None):
        raise InvalidNotification("Exactly one subject is required")
    if not event_key or len(event_key) > 191 or not kind or len(kind) > 32:
        raise InvalidNotification("Invalid event identity")
    if scheduled_at_utc.tzinfo is None or scheduled_at_utc.utcoffset() is None:
        raise InvalidNotification("UTC timestamp required")
    scheduled_at = scheduled_at_utc.astimezone(timezone.utc).replace(tzinfo=None)

    owner_id = _owner_id(db, appointment_id, result_id)
    if owner_id is None or owner_id != patient_id:
        raise InvalidNotification("Subject and recipient do not match")

    def existing_job() -> Notification | None:
        return db.scalar(
            select(Notification)
            .where(Notification.event_key == event_key)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    existing = existing_job()
    if existing is not None:
        if not _same_event(
            existing,
            patient_id=patient_id,
            appointment_id=appointment_id,
            result_id=result_id,
            kind=kind,
            scheduled_at=scheduled_at,
        ):
            raise NotificationEventConflict()
        return existing

    patient = db.get(Patient, patient_id)
    if patient is None:
        raise InvalidNotification("Recipient does not exist")
    contact = (patient.phone or "").strip() or None
    job = Notification(
        event_key=event_key,
        patient_id=patient_id,
        appointment_id=appointment_id,
        result_id=result_id,
        kind=kind,
        channel="sms",
        recipient_contact=contact,
        scheduled_at=scheduled_at,
        status="pending" if contact else "failed",
        attempt_count=0,
        sent_at=None,
        last_error=None if contact else "Не указан телефон",
    )
    try:
        with db.begin_nested():
            db.add(job)
            db.flush()
    except IntegrityError:
        existing = existing_job()
        if existing is None:
            raise
        if not _same_event(
            existing,
            patient_id=patient_id,
            appointment_id=appointment_id,
            result_id=result_id,
            kind=kind,
            scheduled_at=scheduled_at,
        ):
            raise NotificationEventConflict() from None
        return existing
    return job
