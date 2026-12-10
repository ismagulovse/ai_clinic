"""Educational service catalog owned by scheduling."""

from sqlalchemy import insert, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from clinic_api.modules.scheduling.models import Service

SERVICES = (
    ("CONSULT_THERAPY", "Консультация терапевта", "consultation", None),
    ("CONSULT_CARDIO", "Консультация кардиолога", "consultation", None),
    ("HB", "Гемоглобин", "analysis", "HB"),
    ("GLU", "Глюкоза", "analysis", "GLU"),
)


class ServiceSeedConflict(Exception):
    """A stable educational code already has different catalog attributes."""


def seed_services(connection: Connection) -> None:
    """Insert missing services in the caller's transaction; never rewrite rows."""
    for code, name, kind, analyte_code in SERVICES:
        existing = connection.execute(
            select(Service.__table__).where(Service.code == code)
        ).one_or_none()
        expected = {
            "code": code,
            "name": name,
            "kind": kind,
            "default_analyte_code": analyte_code,
        }
        if existing is None:
            connection.execute(insert(Service).values(**expected))
        elif existing._mapping["archived_at"] is not None or any(
            existing._mapping[key] != value for key, value in expected.items()
        ):
            raise ServiceSeedConflict(
                "Existing service differs from educational catalog"
            )


def get_service_by_code(session: Session, code: str) -> Service | None:
    """Read an active service by its exact code without mutating the session."""
    with session.no_autoflush:
        service = session.scalar(
            select(Service).where(Service.code == code, Service.archived_at.is_(None))
        )
    return service if service is not None and service.code == code else None
