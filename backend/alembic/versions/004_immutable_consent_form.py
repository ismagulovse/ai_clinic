"""Keep every published consent revision stable for historical signatures.

Revision ID: 004_immutable_consent_form
Revises: 003_schedule_appointment
"""

from collections.abc import Sequence

from alembic import op

revision: str = "004_immutable_consent_form"
down_revision: str | None = "003_schedule_appointment"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE TRIGGER trg_consent_form_no_update "
        "BEFORE UPDATE ON consent_form FOR EACH ROW "
        "SIGNAL SQLSTATE '45000' "
        "SET MESSAGE_TEXT = 'Published consent revisions are immutable'"
    )
    op.execute(
        "CREATE TRIGGER trg_consent_form_no_delete "
        "BEFORE DELETE ON consent_form FOR EACH ROW "
        "SIGNAL SQLSTATE '45000' "
        "SET MESSAGE_TEXT = 'Published consent revisions are immutable'"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_consent_form_no_delete")
    op.execute("DROP TRIGGER IF EXISTS trg_consent_form_no_update")
