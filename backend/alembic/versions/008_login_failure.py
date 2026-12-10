"""Create shared failed-login counters.

Revision ID: 008_login_failure
Revises: 007_import_notification
"""

import sqlalchemy as sa
from alembic import op

revision = "008_login_failure"
down_revision = "007_import_notification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "login_failure",
        sa.Column("pair_key", sa.String(64), primary_key=True),
        sa.Column("failures", sa.Integer, nullable=False),
        sa.Column("window_start", sa.DateTime, nullable=False),
        sa.CheckConstraint("failures >= 0", name="ck_login_failure_nonnegative"),
    )


def downgrade() -> None:
    op.drop_table("login_failure")
