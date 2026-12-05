"""Shared catalog and policy data owned by scheduling."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from clinic_api.database import Base


class InsurancePolicy(Base):
    __tablename__ = "insurance_policy"
    __table_args__ = (
        UniqueConstraint("patient_id", "policy_id", name="uq_policy_patient_identity"),
        UniqueConstraint(
            "policy_type", "insurer_name", "policy_number", name="uq_policy_identity"
        ),
        CheckConstraint(
            "REGEXP_LIKE(policy_type, '[^[:space:]]')",
            name="ck_policy_type_nonempty",
        ),
        CheckConstraint(
            "REGEXP_LIKE(policy_number, '[^[:space:]]')",
            name="ck_policy_number_nonempty",
        ),
        CheckConstraint(
            "REGEXP_LIKE(insurer_name, '[^[:space:]]')",
            name="ck_insurer_name_nonempty",
        ),
        CheckConstraint(
            "valid_from IS NULL OR valid_until IS NULL OR valid_until >= valid_from",
            name="ck_policy_dates",
        ),
        CheckConstraint(
            "check_status IN ('unknown', 'active', 'inactive', 'error')",
            name="ck_policy_status",
        ),
    )

    policy_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    patient_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("patient.patient_id", name="fk_policy_patient", ondelete="RESTRICT"),
        nullable=False,
    )
    policy_type: Mapped[str] = mapped_column(String(16), nullable=False)
    policy_number: Mapped[str] = mapped_column(String(64), nullable=False)
    insurer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    check_status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'unknown'")
    )
    checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    check_source: Mapped[str | None] = mapped_column(String(120))


class Service(Base):
    __tablename__ = "service"
    __table_args__ = (
        UniqueConstraint("code", name="uq_service_code"),
        CheckConstraint("kind IN ('consultation', 'analysis')", name="ck_service_kind"),
    )

    service_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    default_analyte_code: Mapped[str | None] = mapped_column(String(64))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)


class DoctorService(Base):
    __tablename__ = "doctor_service"
    __table_args__ = (PrimaryKeyConstraint("doctor_id", "service_id"),)

    doctor_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "doctor.doctor_id", name="fk_doctor_service_doctor", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    service_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "service.service_id", name="fk_doctor_service_service", ondelete="RESTRICT"
        ),
        nullable=False,
    )


class ScheduleSlot(Base):
    __tablename__ = "schedule_slot"
    __table_args__ = (
        UniqueConstraint("doctor_id", "starts_at", name="uq_schedule_doctor_start"),
        CheckConstraint("ends_at > starts_at", name="ck_schedule_interval"),
    )

    slot_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    doctor_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("doctor.doctor_id", name="fk_slot_doctor", ondelete="RESTRICT"),
        nullable=False,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    is_open: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("1")
    )


class Appointment(Base):
    __tablename__ = "appointment"
    __table_args__ = (
        UniqueConstraint("request_id", name="uq_appointment_request_id"),
        UniqueConstraint("active_slot_id", name="uq_appointment_active_slot"),
        ForeignKeyConstraint(
            ["patient_id", "policy_id"],
            ["insurance_policy.patient_id", "insurance_policy.policy_id"],
            name="fk_appointment_policy_patient",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('booked', 'confirmed', 'completed', 'cancelled', 'no_show')",
            name="ck_appointment_status",
        ),
        CheckConstraint(
            "booking_source COLLATE utf8mb4_bin IN "
            "('patient', 'admin', 'offline', 'live_queue')",
            name="ck_appointment_source",
        ),
    )

    appointment_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    patient_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "patient.patient_id", name="fk_appointment_patient", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    slot_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "schedule_slot.slot_id", name="fk_appointment_slot", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    service_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "service.service_id", name="fk_appointment_service", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    policy_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'booked'")
    )
    booking_source: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    late_notice_at: Mapped[datetime | None] = mapped_column(DateTime)
    policy_status_at_booking: Mapped[str | None] = mapped_column(String(16))
    policy_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    active_slot_id: Mapped[int | None] = mapped_column(
        BigInteger,
        Computed(
            "CASE WHEN status = 'cancelled' THEN NULL ELSE slot_id END", persisted=True
        ),
        nullable=True,
    )
