"""Durable notification jobs; enqueueing and delivery are later tasks."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from clinic_api.database import Base


class Notification(Base):
    __tablename__ = "notification"
    __table_args__ = (
        UniqueConstraint("event_key", name="uq_notification_event_key"),
        CheckConstraint(
            "(appointment_id IS NULL) <> (result_id IS NULL)",
            name="ck_notification_subject_xor",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_notification_attempt_count"),
        CheckConstraint(
            "status COLLATE utf8mb4_bin IN ('pending', 'sent', 'failed', 'cancelled')",
            name="ck_notification_status",
        ),
        CheckConstraint(
            "status <> 'sent' OR sent_at IS NOT NULL",
            name="ck_notification_sent_at",
        ),
        Index("ix_notification_status_scheduled_at", "status", "scheduled_at"),
        Index("ix_notification_appointment_id", "appointment_id"),
        Index("ix_notification_result_id", "result_id"),
    )

    notification_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    patient_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "patient.patient_id", name="fk_notification_patient", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    appointment_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(
            "appointment.appointment_id",
            name="fk_notification_appointment",
            ondelete="RESTRICT",
        ),
    )
    result_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(
            "lab_result.result_id", name="fk_notification_result", ondelete="RESTRICT"
        ),
    )
    event_key: Mapped[str] = mapped_column(
        String(191, collation="utf8mb4_0900_bin"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    recipient_contact: Mapped[str | None] = mapped_column(String(255))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
