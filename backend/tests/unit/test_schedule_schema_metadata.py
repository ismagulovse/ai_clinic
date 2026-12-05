"""Schema contract for schedule slots and appointment history."""

from sqlalchemy import CheckConstraint, Computed, UniqueConstraint

from clinic_api.models import Base


def test_schedule_tables_join_shared_metadata() -> None:
    tables = Base.metadata.tables
    assert {"schedule_slot", "appointment"} <= set(tables)
    assert len(tables) == 11


def test_appointment_keeps_request_and_active_slot_unique() -> None:
    table = Base.metadata.tables["appointment"]
    uniques = {
        (constraint.name, tuple(column.name for column in constraint.columns))
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert ("uq_appointment_request_id", ("request_id",)) in uniques
    assert ("uq_appointment_active_slot", ("active_slot_id",)) in uniques
    assert isinstance(table.c.active_slot_id.computed, Computed)
    assert table.c.reason.nullable
    assert table.c.late_notice_at.nullable
    assert not table.c.request_id.nullable


def test_policy_ownership_has_composite_foreign_key() -> None:
    table = Base.metadata.tables["appointment"]
    composite_targets = {
        tuple(
            foreign.column.table.name + "." + foreign.column.name
            for foreign in fk.elements
        )
        for fk in table.foreign_key_constraints
    }
    assert (
        "insurance_policy.patient_id",
        "insurance_policy.policy_id",
    ) in composite_targets


def test_appointment_values_use_case_sensitive_checks() -> None:
    table = Base.metadata.tables["appointment"]
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert "status COLLATE utf8mb4_bin IN" in checks["ck_appointment_status"]
    assert "booking_source COLLATE utf8mb4_bin IN" in checks["ck_appointment_source"]


def test_slot_has_doctor_start_unique_and_valid_interval() -> None:
    table = Base.metadata.tables["schedule_slot"]
    assert any(
        isinstance(constraint, UniqueConstraint)
        and constraint.name == "uq_schedule_doctor_start"
        for constraint in table.constraints
    )
    assert table.c.doctor_id.foreign_keys
    assert not table.c.starts_at.nullable
    assert not table.c.ends_at.nullable
