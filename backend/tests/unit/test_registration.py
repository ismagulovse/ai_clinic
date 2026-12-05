"""Server-side registration validation and password handling."""

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from clinic_api.modules.access.dates import clinic_today
from clinic_api.modules.access.passwords import hash_password
from clinic_api.modules.access.schemas import RegistrationInput

VALID = {
    "login": " patient_1 ",
    "password": "example-password",
    "full_name": " Тестовый Пациент ",
    "birth_date": "2000-01-15",
    "phone": None,
    "email": "patient@example.test",
}


def test_normalizes_fields_and_allows_email_without_phone():
    data = RegistrationInput.model_validate({**VALID, "role": "admin"})
    assert data.login == "patient_1"
    assert data.full_name == "Тестовый Пациент"
    assert data.birth_date == date(2000, 1, 15)
    assert data.phone is None
    assert data.email == "patient@example.test"
    assert "role" not in data.model_fields_set


@pytest.mark.parametrize(
    "changes",
    [
        {"login": "   "},
        {"password": ""},
        {"full_name": "   "},
        {"birth_date": "2025-02-30"},
        {"birth_date": "2000/01/15"},
        {"phone": None, "email": None},
        {"phone": "---", "email": "patient@example.test"},
        {"phone": None, "email": "invalid"},
    ],
)
def test_rejects_invalid_direct_values(changes):
    with pytest.raises(ValidationError):
        RegistrationInput.model_validate({**VALID, **changes})


def test_rejects_future_birth_date_using_clinic_day():
    data = RegistrationInput.model_validate({**VALID, "birth_date": "2026-12-05"})
    with pytest.raises(ValueError):
        data.validate_for_today(date(2026, 12, 4))
    data.validate_for_today(date(2026, 12, 5))


def test_clinic_day_crosses_moscow_midnight():
    before = datetime(2026, 12, 4, 20, 59, tzinfo=timezone.utc)
    after = datetime(2026, 12, 4, 21, 1, tzinfo=timezone.utc)
    assert clinic_today("Europe/Moscow", before) == date(2026, 12, 4)
    assert clinic_today("Europe/Moscow", after) == date(2026, 12, 5)


def test_argon2id_hash_is_verifiable_and_not_plaintext():
    from pwdlib import PasswordHash

    plain = "test-sentinel-password"
    encoded = hash_password(plain)
    assert encoded.startswith("$argon2id$")
    assert plain not in encoded
    hasher = PasswordHash.recommended()
    assert hasher.verify(plain, encoded)
    assert not hasher.verify("wrong", encoded)
    parameters = dict(part.split("=", 1) for part in encoded.split("$")[3].split(","))
    assert int(parameters["m"]) >= 19456
    assert int(parameters["t"]) >= 2
    assert int(parameters["p"]) >= 1
