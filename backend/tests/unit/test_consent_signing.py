"""Consent signing contract without a live database."""

from datetime import date
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from clinic_api.modules.access.consents import signing
from clinic_api.modules.access.consents.service import ConsentDocument
from clinic_api.modules.access.schemas import ConsentSigningInput
from clinic_api.modules.access.sessions import Principal

DOCS = [
    ConsentDocument(i, str(i), "v1", f"Акт {i}", date(2026, 1, 1), True, "text")
    for i in (1, 2, 3)
]


@pytest.mark.parametrize(
    "body",
    [
        {"document_ids": [1, 2]},
        {"document_ids": [1, 1, 2]},
        {"document_ids": [1, 2, 3], "patient_id": 4},
        {"document_ids": [True, 2, 3]},
        {"document_ids": ["1", 2, 3]},
    ],
)
def test_request_requires_exact_three_ids_and_no_patient_id(body):
    with pytest.raises(ValidationError):
        ConsentSigningInput.model_validate(body)


def test_patient_role_is_required():
    db = MagicMock()
    principal = Principal(1, 2, "doctor", False)
    with pytest.raises(signing.AuthError):
        signing.own_patient_id(db, principal)
    db.scalar.assert_not_called()


def test_check_reports_exact_missing_revisions(monkeypatch):
    monkeypatch.setattr(signing, "current_documents", lambda _db, _date: DOCS)
    db = MagicMock()
    db.scalars.return_value.all.return_value = [1, 3]
    check = signing.check_required_consents(db, 9, date(2026, 12, 10))
    assert not check.complete
    assert [item.id for item in check.missing] == [2]


def test_signing_rejects_stale_and_partial_before_any_write(monkeypatch):
    monkeypatch.setattr(signing, "current_documents", lambda _db, _date: DOCS)
    db = MagicMock()
    with pytest.raises(signing.ConsentDocumentsChanged):
        signing.sign_current_consents(db, 9, date(2026, 12, 10), [1, 2, 4])
    with pytest.raises(signing.ConsentsIncomplete) as error:
        signing.sign_current_consents(db, 9, date(2026, 12, 10), [1, 2])
    assert [item.id for item in error.value.missing] == [3]
    db.add.assert_not_called()


def test_repeat_does_not_replace_evidence(monkeypatch):
    monkeypatch.setattr(signing, "current_documents", lambda _db, _date: DOCS)
    db = MagicMock()
    db.scalars.return_value.all.return_value = [1, 2, 3]
    assert signing.sign_current_consents(db, 9, date(2026, 12, 10), [3, 2, 1]) == [
        1,
        2,
        3,
    ]
    db.add.assert_not_called()
