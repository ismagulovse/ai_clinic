"""The schema contract is visible without connecting to MySQL."""

from sqlalchemy import BigInteger, String

from clinic_api.models import Base


def test_common_tables_and_string_identifiers() -> None:
    tables = Base.metadata.tables
    assert set(tables) == {
        "user_account",
        "patient",
        "doctor",
        "admin_profile",
        "insurance_policy",
        "consent_form",
        "patient_consent",
        "service",
        "doctor_service",
    }
    assert isinstance(tables["user_account"].c.user_id.type, BigInteger)
    assert isinstance(tables["patient"].c.patient_number.type, String)
    assert isinstance(tables["insurance_policy"].c.policy_number.type, String)
    assert "password" not in tables["user_account"].c
    assert "password_hash" in tables["user_account"].c


def test_doctor_service_has_composite_primary_key_and_foreign_keys() -> None:
    table = Base.metadata.tables["doctor_service"]
    assert set(table.primary_key.columns.keys()) == {"doctor_id", "service_id"}
    assert {fk.target_fullname for fk in table.foreign_keys} == {
        "doctor.doctor_id",
        "service.service_id",
    }
