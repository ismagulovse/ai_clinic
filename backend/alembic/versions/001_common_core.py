"""Create common account, profile, consent and service tables.

Revision ID: 001_common_core
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "001_common_core"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_account",
        sa.Column("user_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("login", sa.String(191), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False
        ),
        sa.Column(
            "two_factor_enabled",
            sa.Boolean(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "must_change_initial_password",
            sa.Boolean(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("login", name="uq_user_account_login"),
        sa.CheckConstraint(
            "role IN ('patient', 'doctor', 'admin')", name="ck_user_role"
        ),
    )
    op.create_table(
        "patient",
        sa.Column("patient_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("patient_number", sa.String(32), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("phone", sa.String(32)),
        sa.Column("email", sa.String(255)),
        sa.Column("archived_at", sa.DateTime()),
        sa.PrimaryKeyConstraint("patient_id"),
        sa.UniqueConstraint("patient_number", name="uq_patient_number"),
        sa.UniqueConstraint("user_id", name="uq_patient_user"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user_account.user_id"],
            name="fk_patient_user",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "doctor",
        sa.Column("doctor_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("position", sa.String(120), nullable=False),
        sa.Column("specialty", sa.String(120), nullable=False),
        sa.Column("archived_at", sa.DateTime()),
        sa.PrimaryKeyConstraint("doctor_id"),
        sa.UniqueConstraint("user_id", name="uq_doctor_user"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user_account.user_id"],
            name="fk_doctor_user",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "admin_profile",
        sa.Column("admin_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("position", sa.String(120), nullable=False),
        sa.PrimaryKeyConstraint("admin_id"),
        sa.UniqueConstraint("user_id", name="uq_admin_profile_user"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user_account.user_id"],
            name="fk_admin_user",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "insurance_policy",
        sa.Column("policy_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.BigInteger(), nullable=False),
        sa.Column("policy_type", sa.String(16), nullable=False),
        sa.Column("policy_number", sa.String(64), nullable=False),
        sa.Column("insurer_name", sa.String(255), nullable=False),
        sa.Column("valid_from", sa.Date()),
        sa.Column("valid_until", sa.Date()),
        sa.Column(
            "check_status",
            sa.String(16),
            server_default=sa.text("'unknown'"),
            nullable=False,
        ),
        sa.Column("checked_at", sa.DateTime()),
        sa.Column("check_source", sa.String(120)),
        sa.PrimaryKeyConstraint("policy_id"),
        sa.UniqueConstraint(
            "policy_type", "insurer_name", "policy_number", name="uq_policy_identity"
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient.patient_id"],
            name="fk_policy_patient",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "REGEXP_LIKE(policy_type, '[^[:space:]]')",
            name="ck_policy_type_nonempty",
        ),
        sa.CheckConstraint(
            "REGEXP_LIKE(policy_number, '[^[:space:]]')",
            name="ck_policy_number_nonempty",
        ),
        sa.CheckConstraint(
            "REGEXP_LIKE(insurer_name, '[^[:space:]]')",
            name="ck_insurer_name_nonempty",
        ),
        sa.CheckConstraint(
            "valid_from IS NULL OR valid_until IS NULL OR valid_until >= valid_from",
            name="ck_policy_dates",
        ),
        sa.CheckConstraint(
            "check_status IN ('unknown', 'active', 'inactive', 'error')",
            name="ck_policy_status",
        ),
    )
    op.create_table(
        "consent_form",
        sa.Column(
            "consent_form_id", sa.BigInteger(), autoincrement=True, nullable=False
        ),
        sa.Column("document_number", sa.String(64), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("document_ref", sa.String(512), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("consent_form_id"),
        sa.UniqueConstraint(
            "document_number", "version", name="uq_consent_form_version"
        ),
    )
    op.create_table(
        "patient_consent",
        sa.Column("consent_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.BigInteger(), nullable=False),
        sa.Column("consent_form_id", sa.BigInteger(), nullable=False),
        sa.Column("signed_at", sa.DateTime(), nullable=False),
        sa.Column("signing_method", sa.String(64), nullable=False),
        sa.Column("evidence_ref", sa.String(512), nullable=False),
        sa.PrimaryKeyConstraint("consent_id"),
        sa.UniqueConstraint(
            "patient_id", "consent_form_id", name="uq_patient_consent_form"
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient.patient_id"],
            name="fk_consent_patient",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["consent_form_id"],
            ["consent_form.consent_form_id"],
            name="fk_consent_form",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "service",
        sa.Column("service_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("default_analyte_code", sa.String(64)),
        sa.Column("archived_at", sa.DateTime()),
        sa.PrimaryKeyConstraint("service_id"),
        sa.UniqueConstraint("code", name="uq_service_code"),
        sa.CheckConstraint(
            "kind IN ('consultation', 'analysis')", name="ck_service_kind"
        ),
    )


def downgrade() -> None:
    op.drop_table("service")
    op.drop_table("patient_consent")
    op.drop_table("consent_form")
    op.drop_table("insurance_policy")
    op.drop_table("admin_profile")
    op.drop_table("doctor")
    op.drop_table("patient")
    op.drop_table("user_account")
