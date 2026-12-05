"""Create medical history and immutable deletion snapshots.

Revision ID: 006_medical_history
Revises: 005_auth_session
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "006_medical_history"
down_revision: str | None = "005_auth_session"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id(name: str) -> sa.Column:
    return sa.Column(name, sa.BigInteger(), primary_key=True, autoincrement=True)


def _fk(
    name: str, parent: str, constraint: str, *, nullable: bool = False
) -> sa.Column:
    return sa.Column(
        name,
        sa.BigInteger(),
        sa.ForeignKey(parent, name=constraint, ondelete="RESTRICT"),
        nullable=nullable,
    )


def upgrade() -> None:
    op.create_table(
        "visit",
        _id("visit_id"),
        _fk("appointment_id", "appointment.appointment_id", "fk_visit_appointment"),
        sa.Column("actual_started_at", sa.DateTime(), nullable=False),
        sa.Column("actual_ended_at", sa.DateTime()),
        sa.Column("clinical_notes", sa.Text()),
        sa.Column("archived_at", sa.DateTime()),
        sa.UniqueConstraint("appointment_id", name="uq_visit_appointment"),
        sa.CheckConstraint(
            "actual_ended_at IS NULL OR actual_ended_at >= actual_started_at",
            name="ck_visit_interval",
        ),
    )
    op.create_table(
        "visit_service",
        _id("visit_service_id"),
        _fk("visit_id", "visit.visit_id", "fk_visit_service_visit"),
        _fk("service_id", "service.service_id", "fk_visit_service_service"),
        sa.Column("performed_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "lab_result",
        _id("result_id"),
        _fk(
            "visit_service_id",
            "visit_service.visit_service_id",
            "fk_lab_result_visit_service",
        ),
        sa.Column("analyte_code", sa.String(64), nullable=False),
        sa.Column("result_value", sa.Numeric(20, 8), nullable=False),
        sa.Column("result_unit", sa.String(32), nullable=False),
        sa.Column("collected_on", sa.Date(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "visit_service_id", "analyte_code", "collected_on", name="uq_lab_result_key"
        ),
    )
    op.create_table(
        "visit_diagnosis",
        _id("diagnosis_id"),
        _fk("visit_id", "visit.visit_id", "fk_diagnosis_visit"),
        sa.Column("diagnosis_code", sa.String(64)),
        sa.Column("diagnosis_text", sa.Text(), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column(
            "primary_visit_id",
            sa.BigInteger(),
            sa.Computed(
                "CASE WHEN is_primary THEN visit_id ELSE NULL END", persisted=True
            ),
        ),
        sa.UniqueConstraint("primary_visit_id", name="uq_visit_primary_diagnosis"),
    )
    op.create_table(
        "prescription",
        _id("prescription_id"),
        _fk("visit_id", "visit.visit_id", "fk_prescription_visit"),
        sa.Column("medication_name", sa.String(255), nullable=False),
        sa.Column("dosage", sa.String(255), nullable=False),
        sa.Column("frequency", sa.String(255), nullable=False),
        sa.Column("duration", sa.String(255)),
        sa.Column("instructions", sa.Text()),
    )
    op.create_table(
        "medical_document",
        _id("document_id"),
        _fk("visit_id", "visit.visit_id", "fk_medical_document_visit"),
        _fk(
            "author_doctor_id",
            "doctor.doctor_id",
            "fk_medical_document_author",
            nullable=True,
        ),
        sa.Column("supersedes_id", sa.BigInteger()),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("document_number", sa.String(64)),
        sa.Column("issued_at", sa.DateTime()),
        sa.Column("file_ref", sa.String(512)),
        sa.Column("signature_ref", sa.String(512)),
        sa.UniqueConstraint("document_number", name="uq_medical_document_number"),
        sa.UniqueConstraint("supersedes_id", name="uq_medical_document_supersedes"),
        sa.UniqueConstraint(
            "document_id", "visit_id", "kind", name="uq_medical_document_version_parent"
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id", "visit_id", "kind"],
            [
                "medical_document.document_id",
                "medical_document.visit_id",
                "medical_document.kind",
            ],
            name="fk_medical_document_previous_version",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "kind COLLATE utf8mb4_bin IN ('extract', 'prescription', 'referral')",
            name="ck_medical_document_kind",
        ),
        sa.CheckConstraint(
            "status COLLATE utf8mb4_bin IN ('draft', 'issued')",
            name="ck_medical_document_status",
        ),
        sa.CheckConstraint(
            "status <> 'issued' OR (author_doctor_id IS NOT NULL "
            "AND document_number IS NOT NULL "
            "AND REGEXP_LIKE(document_number, '[^[:space:]]') "
            "AND issued_at IS NOT NULL AND file_ref IS NOT NULL "
            "AND REGEXP_LIKE(file_ref, '[^[:space:]]'))",
            name="ck_medical_document_issued_fields",
        ),
    )
    op.create_table(
        "review",
        _id("review_id"),
        _fk("visit_id", "visit.visit_id", "fk_review_visit"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("rating", sa.Integer()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("visit_id", name="uq_review_visit"),
        sa.CheckConstraint(
            "rating IS NULL OR rating BETWEEN 1 AND 5", name="ck_review_rating"
        ),
    )
    op.execute("""
        CREATE TRIGGER trg_medical_document_not_self_insert
        BEFORE INSERT ON medical_document FOR EACH ROW
        BEGIN
            IF NEW.supersedes_id IS NOT NULL
               AND NEW.supersedes_id = NEW.document_id
            THEN SIGNAL SQLSTATE '45000'
                 SET MESSAGE_TEXT = 'document cannot supersede itself';
            END IF;
        END
    """)
    op.execute("""
        CREATE TRIGGER trg_medical_document_not_self_update
        BEFORE UPDATE ON medical_document FOR EACH ROW
        BEGIN
            IF NEW.supersedes_id IS NOT NULL
               AND NEW.supersedes_id = NEW.document_id
            THEN SIGNAL SQLSTATE '45000'
                 SET MESSAGE_TEXT = 'document cannot supersede itself';
            END IF;
        END
    """)
    op.create_table(
        "deletion_operation",
        sa.Column("operation_key", sa.String(64), primary_key=True),
        sa.Column("selected_set", sa.JSON(), nullable=False),
        sa.Column("file_refs", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('prepared', 'files_pending', 'failed', 'completed')",
            name="ck_deletion_operation_status",
        ),
        sa.CheckConstraint(
            "status <> 'failed' OR (error_message IS NOT NULL "
            "AND REGEXP_LIKE(error_message, '[^[:space:]]'))",
            name="ck_deletion_operation_failed_error",
        ),
    )
    op.execute("""
        CREATE TRIGGER trg_deletion_operation_immutable_update
        BEFORE UPDATE ON deletion_operation FOR EACH ROW
        BEGIN
            IF NEW.operation_key <> OLD.operation_key
               OR SHA2(CAST(NEW.selected_set AS CHAR CHARACTER SET utf8mb4), 256)
                  <> SHA2(CAST(OLD.selected_set AS CHAR CHARACTER SET utf8mb4), 256)
               OR SHA2(CAST(NEW.file_refs AS CHAR CHARACTER SET utf8mb4), 256)
                  <> SHA2(CAST(OLD.file_refs AS CHAR CHARACTER SET utf8mb4), 256)
            THEN SIGNAL SQLSTATE '45000'
                 SET MESSAGE_TEXT = 'deletion snapshot is immutable';
            END IF;
        END
    """)
    op.execute("""
        CREATE TRIGGER trg_deletion_operation_no_delete
        BEFORE DELETE ON deletion_operation FOR EACH ROW
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'deletion journal cannot be deleted'
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_medical_document_not_self_update")
    op.execute("DROP TRIGGER IF EXISTS trg_medical_document_not_self_insert")
    op.execute("DROP TRIGGER IF EXISTS trg_deletion_operation_no_delete")
    op.execute("DROP TRIGGER IF EXISTS trg_deletion_operation_immutable_update")
    for table in (
        "deletion_operation",
        "review",
        "medical_document",
        "prescription",
        "visit_diagnosis",
        "lab_result",
        "visit_service",
        "visit",
    ):
        op.drop_table(table)
