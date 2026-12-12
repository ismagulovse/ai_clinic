"""One disposable MySQL scenario for TASK-040 queue durability and rollback."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from test_import_notification_migration import (
    _seed_medical_history,
    upgrade,
)

from clinic_api.modules.notifications.models import Notification
from clinic_api.modules.notifications.queue import enqueue_notification

pytestmark = pytest.mark.integration
pytest_plugins = ("test_import_notification_migration",)


def test_queue_uses_caller_transaction_and_survives_new_session(mysql):
    upgrade(mysql, "006_medical_history")
    _, patient, appointment, _, _ = _seed_medical_history(mysql)
    upgrade(mysql, "head")
    with mysql.begin() as connection:
        connection.execute(
            text("UPDATE patient SET phone = :phone WHERE patient_id = :patient"),
            {"phone": "+79990000040", "patient": patient},
        )

    when = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)
    with Session(mysql) as db, db.begin():
        first = enqueue_notification(
            db,
            event_key="task040-event",
            patient_id=patient,
            appointment_id=appointment,
            kind="reminder",
            scheduled_at_utc=when,
        )
        repeated = enqueue_notification(
            db,
            event_key="task040-event",
            patient_id=patient,
            appointment_id=appointment,
            kind="reminder",
            scheduled_at_utc=when,
        )
        assert first.notification_id == repeated.notification_id
        saved_id = first.notification_id

    with Session(mysql) as db:
        saved = db.get(Notification, saved_id)
        assert saved is not None
        assert saved.status == "pending"
        assert saved.attempt_count == 0
        assert saved.recipient_contact == "+79990000040"
        assert db.scalars(select(Notification)).all() == [saved]

    with pytest.raises(RuntimeError), Session(mysql) as db, db.begin():
        enqueue_notification(
            db,
            event_key="task040-rollback",
            patient_id=patient,
            appointment_id=appointment,
            kind="reminder",
            scheduled_at_utc=when,
        )
        raise RuntimeError("rollback caller transaction")

    with Session(mysql) as db:
        assert db.scalar(
            select(Notification).where(Notification.event_key == "task040-rollback")
        ) is None
