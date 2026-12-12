"""Atomic replacement of a doctor's service assignments."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from clinic_api.modules.scheduling.catalog import get_service_by_code
from clinic_api.modules.scheduling.models import DoctorService, Service


class UnknownService(ValueError):
    pass


def list_doctor_services(db: Session, doctor_id: int) -> list[str]:
    return list(
        db.scalars(
            select(Service.code)
            .join(DoctorService, Service.service_id == DoctorService.service_id)
            .where(DoctorService.doctor_id == doctor_id, Service.archived_at.is_(None))
            .order_by(Service.code)
        )
    )


def replace_doctor_services(db: Session, doctor_id: int, codes: list[str]) -> None:
    requested: dict[int, str] = {}
    for code in codes:
        service = get_service_by_code(db, code)
        if service is None:
            raise UnknownService(code)
        requested[service.service_id] = service.code
    current = set(
        db.scalars(
            select(DoctorService.service_id).where(DoctorService.doctor_id == doctor_id)
        )
    )
    desired = set(requested)
    if current - desired:
        db.execute(
            delete(DoctorService).where(
                DoctorService.doctor_id == doctor_id,
                DoctorService.service_id.in_(current - desired),
            )
        )
    for service_id in desired - current:
        db.add(DoctorService(doctor_id=doctor_id, service_id=service_id))
