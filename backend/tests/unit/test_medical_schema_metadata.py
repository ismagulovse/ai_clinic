"""TASK-052 metadata contract for the medical-history migration."""

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKeyConstraint,
    Numeric,
    UniqueConstraint,
)

from clinic_api.models import Base


def test_medical_tables_share_one_metadata_and_have_expected_keys():
    tables = Base.metadata.tables
    names = {
        "visit",
        "visit_service",
        "lab_result",
        "visit_diagnosis",
        "prescription",
        "medical_document",
        "review",
        "deletion_operation",
    }
    assert names <= tables.keys()
    assert {table.metadata for name, table in tables.items() if name in names} == {
        Base.metadata
    }
    assert tables["visit"].c.appointment_id.nullable is False
    assert tables["medical_document"].c.signature_ref.nullable is True
    value_type = tables["lab_result"].c.result_value.type
    assert isinstance(value_type, Numeric)
    assert (value_type.precision, value_type.scale) == (20, 8)
    assert isinstance(tables["visit_diagnosis"].c.primary_visit_id.computed, Computed)

    constraints = {
        constraint.name
        for name in names
        for constraint in tables[name].constraints
        if isinstance(
            constraint, (UniqueConstraint, ForeignKeyConstraint, CheckConstraint)
        )
    }
    assert {
        "uq_visit_appointment",
        "uq_lab_result_key",
        "uq_review_visit",
        "uq_visit_primary_diagnosis",
        "fk_medical_document_previous_version",
        "ck_medical_document_not_self",
        "ck_deletion_operation_status",
    } <= constraints
    previous = next(
        item
        for item in tables["medical_document"].constraints
        if item.name == "fk_medical_document_previous_version"
    )
    assert [element.parent.name for element in previous.elements] == [
        "supersedes_id",
        "visit_id",
        "kind",
    ]
    assert [element.column.name for element in previous.elements] == [
        "document_id",
        "visit_id",
        "kind",
    ]


def test_medical_children_restrict_parent_deletion():
    for name in (
        "visit",
        "visit_service",
        "lab_result",
        "visit_diagnosis",
        "prescription",
        "medical_document",
        "review",
    ):
        for constraint in Base.metadata.tables[name].foreign_key_constraints:
            assert constraint.ondelete == "RESTRICT"


def test_required_document_and_failed_error_reject_all_whitespace():
    document = Base.metadata.tables["medical_document"]
    issued = next(
        constraint
        for constraint in document.constraints
        if constraint.name == "ck_medical_document_issued_fields"
    )
    assert "REGEXP_LIKE(document_number, '[^[:space:]]')" in str(issued.sqltext)
    assert "REGEXP_LIKE(file_ref, '[^[:space:]]')" in str(issued.sqltext)

    journal = Base.metadata.tables["deletion_operation"]
    error = next(
        constraint
        for constraint in journal.constraints
        if constraint.name == "ck_deletion_operation_failed_error"
    )
    assert "REGEXP_LIKE(error_message, '[^[:space:]]')" in str(error.sqltext)
