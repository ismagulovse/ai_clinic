"""Shared catalog and policy data owned by scheduling."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from clinic_api.database import Base


class InsurancePolicy(Base):
    __tablename__ = "insurance_policy"
    __table_args__ = (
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
