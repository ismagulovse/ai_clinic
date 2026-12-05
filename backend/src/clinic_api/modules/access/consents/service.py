"""Read the current public educational revisions without modifying consent data."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.engine import Connection

from clinic_api.modules.access.consents.catalog import (
    ACT_NUMBERS,
    ConsentCatalogError,
    load_text,
)
from clinic_api.modules.access.models import ConsentForm


class ConsentDocumentsUnavailable(Exception):
    """The published set is missing, ambiguous, or unreadable."""


class ConsentDocumentNotFound(Exception):
    """A requested historical revision does not exist."""


@dataclass(frozen=True)
class ConsentDocument:
    id: int
    number: str
    version: str
    title: str
    effective_from: date
    required: bool
    text: str

    def public(self) -> dict[str, int | str | bool]:
        return {
            "id": self.id,
            "number": self.number,
            "version": self.version,
            "title": self.title,
            "effective_from": self.effective_from.isoformat(),
            "required": self.required,
            "educational": True,
            "text": self.text,
        }


def _document(row) -> ConsentDocument:
    try:
        body = load_text(row["document_ref"])
    except ConsentCatalogError as exc:
        raise ConsentDocumentsUnavailable from exc
    return ConsentDocument(
        id=row["consent_form_id"],
        number=row["document_number"],
        version=row["version"],
        title=row["title"],
        effective_from=row["effective_from"],
        required=bool(row["is_required"]),
        text=body,
    )


def current_documents(
    connection: Connection, clinic_date: date
) -> list[ConsentDocument]:
    rows = connection.execute(
        select(ConsentForm.__table__).where(
            ConsentForm.document_number.in_(ACT_NUMBERS),
            ConsentForm.effective_from <= clinic_date,
        )
    ).mappings().all()
    selected: list[ConsentDocument] = []
    for number in ACT_NUMBERS:
        candidates = [row for row in rows if row["document_number"] == number]
        if not candidates:
            raise ConsentDocumentsUnavailable
        latest = max(row["effective_from"] for row in candidates)
        current = [row for row in candidates if row["effective_from"] == latest]
        if len(current) != 1 or not current[0]["is_required"]:
            raise ConsentDocumentsUnavailable
        selected.append(_document(current[0]))
    return selected


def document_by_id(connection: Connection, document_id: int) -> ConsentDocument:
    row = connection.execute(
        select(ConsentForm.__table__).where(
            ConsentForm.consent_form_id == document_id
        )
    ).mappings().one_or_none()
    if row is None:
        raise ConsentDocumentNotFound
    return _document(row)
