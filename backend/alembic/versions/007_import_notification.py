"""Create import provenance and notification jobs.

Revision ID: 007_import_notification
Revises: 006_medical_history
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "007_import_notification"
down_revision: str | None = "006_medical_history"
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
        "import_batch",
        _id("batch_id"),
        _fk("uploaded_by", "user_account.user_id", "fk_import_batch_uploader"),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('pending', 'completed', 'partial', 'failed')",
            name="ck_import_batch_status",
        ),
    )
    op.create_table(
        "import_row",
        _id("row_id"),
        _fk("batch_id", "import_batch.batch_id", "fk_import_row_batch"),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error_message", sa.Text()),
        _fk("result_id", "lab_result.result_id", "fk_import_row_result", nullable=True),
        sa.UniqueConstraint(
            "batch_id", "row_number", name="uq_import_row_batch_number"
        ),
        sa.CheckConstraint("`row_number` > 0", name="ck_import_row_number"),
        sa.CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('pending', 'imported', 'duplicate', 'error', 'conflict')",
            name="ck_import_row_status",
        ),
    )
    op.create_index("ix_import_row_result_id", "import_row", ["result_id"])
    op.create_table(
        "notification",
        _id("notification_id"),
        _fk("patient_id", "patient.patient_id", "fk_notification_patient"),
        _fk(
            "appointment_id",
            "appointment.appointment_id",
            "fk_notification_appointment",
            nullable=True,
        ),
        _fk(
            "result_id", "lab_result.result_id", "fk_notification_result", nullable=True
        ),
        sa.Column(
            "event_key", sa.String(191, collation="utf8mb4_0900_bin"), nullable=False
        ),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("recipient_contact", sa.String(255)),
        sa.Column("scheduled_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column(
            "attempt_count", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("sent_at", sa.DateTime()),
        sa.Column("last_error", sa.Text()),
        sa.UniqueConstraint("event_key", name="uq_notification_event_key"),
        sa.CheckConstraint(
            "(appointment_id IS NULL) <> (result_id IS NULL)",
            name="ck_notification_subject_xor",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_notification_attempt_count"),
        sa.CheckConstraint(
            "status COLLATE utf8mb4_bin IN ('pending', 'sent', 'failed', 'cancelled')",
            name="ck_notification_status",
        ),
        sa.CheckConstraint(
            "status <> 'sent' OR sent_at IS NOT NULL",
            name="ck_notification_sent_at",
        ),
    )
    op.create_index(
        "ix_notification_status_scheduled_at",
        "notification",
        ["status", "scheduled_at"],
    )
    op.create_index(
        "ix_notification_appointment_id", "notification", ["appointment_id"]
    )
    op.create_index("ix_notification_result_id", "notification", ["result_id"])


def downgrade() -> None:
    op.drop_table("notification")
    op.drop_table("import_row")
    op.drop_table("import_batch")
