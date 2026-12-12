"""Data owned by the access module."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from clinic_api.database import Base


class UserAccount(Base):
    __tablename__ = "user_account"
    __table_args__ = (
        UniqueConstraint("login", name="uq_user_account_login"),
        CheckConstraint("role IN ('patient', 'doctor', 'admin')", name="ck_user_role"),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    login: Mapped[str] = mapped_column(String(191), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("1")
    )
    two_factor_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    must_change_initial_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )


class AuthSession(Base):
    __tablename__ = "auth_session"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_auth_session_token_hash"),
        CheckConstraint("expires_at > created_at", name="ck_auth_session_expiry"),
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "user_account.user_id", name="fk_auth_session_user", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)


class Patient(Base):
    __tablename__ = "patient"
    __table_args__ = (
        UniqueConstraint("patient_number", name="uq_patient_number"),
        UniqueConstraint("user_id", name="uq_patient_user"),
    )

    patient_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user_account.user_id", name="fk_patient_user", ondelete="RESTRICT"),
        nullable=False,
    )
    patient_number: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(255))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)


class Doctor(Base):
    __tablename__ = "doctor"
    __table_args__ = (UniqueConstraint("user_id", name="uq_doctor_user"),)

    doctor_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user_account.user_id", name="fk_doctor_user", ondelete="RESTRICT"),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    position: Mapped[str] = mapped_column(String(120), nullable=False)
    specialty: Mapped[str] = mapped_column(String(120), nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)


class AdminProfile(Base):
    __tablename__ = "admin_profile"
    __table_args__ = (UniqueConstraint("user_id", name="uq_admin_profile_user"),)

    admin_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user_account.user_id", name="fk_admin_user", ondelete="RESTRICT"),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    position: Mapped[str] = mapped_column(String(120), nullable=False)


class ConsentForm(Base):
    __tablename__ = "consent_form"
    __table_args__ = (
        UniqueConstraint("document_number", "version", name="uq_consent_form_version"),
    )

    consent_form_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    document_number: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    document_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False)


class PatientConsent(Base):
    __tablename__ = "patient_consent"
    __table_args__ = (
        UniqueConstraint(
            "patient_id", "consent_form_id", name="uq_patient_consent_form"
        ),
    )

    consent_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    patient_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "patient.patient_id", name="fk_consent_patient", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    consent_form_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "consent_form.consent_form_id", name="fk_consent_form", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    signed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    signing_method: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(512), nullable=False)
