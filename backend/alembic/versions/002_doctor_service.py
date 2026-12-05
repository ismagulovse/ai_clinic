"""Add the doctor-service relationship.

Revision ID: 002_doctor_service
Revises: 001_common_core
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "002_doctor_service"
down_revision: str | None = "001_common_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "doctor_service",
        sa.Column("doctor_id", sa.BigInteger(), nullable=False),
        sa.Column("service_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("doctor_id", "service_id"),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctor.doctor_id"],
            name="fk_doctor_service_doctor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["service.service_id"],
            name="fk_doctor_service_service",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    op.drop_table("doctor_service")
