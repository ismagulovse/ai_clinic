"""Idempotent insertion of the three first educational revisions."""

from sqlalchemy import insert, select
from sqlalchemy.engine import Connection

from clinic_api.modules.access.consents.catalog import CATALOG, load_text
from clinic_api.modules.access.models import ConsentForm


class ConsentSeedConflict(Exception):
    """An existing numbered revision differs from the bundled source."""


def seed_consents(connection: Connection) -> None:
    for entry in CATALOG:
        load_text(entry.ref)
        existing = connection.execute(
            select(ConsentForm.__table__).where(
                ConsentForm.document_number == entry.number,
                ConsentForm.version == entry.version,
            )
        ).one_or_none()
        expected = {
            "document_number": entry.number,
            "version": entry.version,
            "title": entry.title,
            "document_ref": entry.ref,
            "effective_from": entry.effective_from,
            "is_required": entry.required,
        }
        if existing is None:
            connection.execute(insert(ConsentForm).values(**expected))
            continue
        if any(existing._mapping[key] != value for key, value in expected.items()):
            raise ConsentSeedConflict("Existing consent revision differs from bundle")
