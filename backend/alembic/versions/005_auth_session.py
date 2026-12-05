"""Persist revocable password sessions.

Revision ID: 005_auth_session
Revises: 004_immutable_consent_form
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "005_auth_session"
down_revision: str | None = "004_immutable_consent_form"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_session",
        sa.Column("session_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("session_id"),
        sa.UniqueConstraint("token_hash", name="uq_auth_session_token_hash"),
        sa.CheckConstraint("expires_at > created_at", name="ck_auth_session_expiry"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user_account.user_id"],
            name="fk_auth_session_user",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    op.drop_table("auth_session")
