"""Add schedule slots and appointments without discarding cancellation history.

Revision ID: 003_schedule_appointment
Revises: 002_doctor_service
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "003_schedule_appointment"
down_revision: str | None = "002_doctor_service"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_policy_patient_identity",
        "insurance_policy",
        ["patient_id", "policy_id"],
    )
    op.create_table(
        "schedule_slot",
        sa.Column("slot_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("doctor_id", sa.BigInteger(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("is_open", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.PrimaryKeyConstraint("slot_id"),
        sa.UniqueConstraint("doctor_id", "starts_at", name="uq_schedule_doctor_start"),
        sa.CheckConstraint("ends_at > starts_at", name="ck_schedule_interval"),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.doctor_id"],
            name="fk_slot_doctor",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "appointment",
        sa.Column(
            "appointment_id", sa.BigInteger(), autoincrement=True, nullable=False
        ),
        sa.Column("patient_id", sa.BigInteger(), nullable=False),
        sa.Column("slot_id", sa.BigInteger(), nullable=False),
        sa.Column("service_id", sa.BigInteger(), nullable=False),
        sa.Column("policy_id", sa.BigInteger(), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column(
            "status", sa.String(16), server_default=sa.text("'booked'"), nullable=False
        ),
        sa.Column("booking_source", sa.String(16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("late_notice_at", sa.DateTime(), nullable=True),
        sa.Column("policy_status_at_booking", sa.String(16), nullable=True),
        sa.Column("policy_checked_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.Column(
            "active_slot_id",
            sa.BigInteger(),
            sa.Computed(
                "CASE WHEN status = 'cancelled' THEN NULL ELSE slot_id END",
                persisted=True,
            ),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("appointment_id"),
        sa.UniqueConstraint("request_id", name="uq_appointment_request_id"),
        sa.UniqueConstraint("active_slot_id", name="uq_appointment_active_slot"),
        sa.CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('booked', 'confirmed', 'completed', 'cancelled', 'no_show')",
            name="ck_appointment_status",
        ),
        sa.CheckConstraint(
            "booking_source COLLATE utf8mb4_bin IN "
            "('patient', 'admin', 'offline', 'live_queue')",
            name="ck_appointment_source",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient.patient_id"],
            name="fk_appointment_patient",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"],
            ["schedule_slot.slot_id"],
            name="fk_appointment_slot",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["service.service_id"],
            name="fk_appointment_service",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id", "policy_id"],
            ["insurance_policy.patient_id", "insurance_policy.policy_id"],
            name="fk_appointment_policy_patient",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    op.drop_table("appointment")
    op.drop_table("schedule_slot")
    op.drop_constraint("uq_policy_patient_identity", "insurance_policy", type_="unique")
