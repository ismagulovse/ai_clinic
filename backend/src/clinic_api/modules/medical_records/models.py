"""Medical history storage; clinical operations are implemented by later tasks."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from clinic_api.database import Base


class Visit(Base):
    __tablename__ = "visit"
    __table_args__ = (
        UniqueConstraint("appointment_id", name="uq_visit_appointment"),
        CheckConstraint(
            "actual_ended_at IS NULL OR actual_ended_at >= actual_started_at",
            name="ck_visit_interval",
        ),
    )

    visit_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    appointment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "appointment.appointment_id",
            name="fk_visit_appointment",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    actual_started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    actual_ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    clinical_notes: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)


class VisitService(Base):
    __tablename__ = "visit_service"

    visit_service_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    visit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "visit.visit_id", name="fk_visit_service_visit", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    service_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "service.service_id", name="fk_visit_service_service", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    performed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class LabResult(Base):
    __tablename__ = "lab_result"
    __table_args__ = (
        UniqueConstraint(
            "visit_service_id", "analyte_code", "collected_on", name="uq_lab_result_key"
        ),
    )

    result_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    visit_service_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "visit_service.visit_service_id",
            name="fk_lab_result_visit_service",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    analyte_code: Mapped[str] = mapped_column(String(64), nullable=False)
    result_value: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    result_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    collected_on: Mapped[date] = mapped_column(Date, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class VisitDiagnosis(Base):
    __tablename__ = "visit_diagnosis"
    __table_args__ = (
        UniqueConstraint("primary_visit_id", name="uq_visit_primary_diagnosis"),
    )

    diagnosis_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    visit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("visit.visit_id", name="fk_diagnosis_visit", ondelete="RESTRICT"),
        nullable=False,
    )
    diagnosis_code: Mapped[str | None] = mapped_column(String(64))
    diagnosis_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False)
    primary_visit_id: Mapped[int | None] = mapped_column(
        BigInteger,
        Computed("CASE WHEN is_primary THEN visit_id ELSE NULL END", persisted=True),
    )


class Prescription(Base):
    __tablename__ = "prescription"

    prescription_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    visit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("visit.visit_id", name="fk_prescription_visit", ondelete="RESTRICT"),
        nullable=False,
    )
    medication_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dosage: Mapped[str] = mapped_column(String(255), nullable=False)
    frequency: Mapped[str] = mapped_column(String(255), nullable=False)
    duration: Mapped[str | None] = mapped_column(String(255))
    instructions: Mapped[str | None] = mapped_column(Text)


class MedicalDocument(Base):
    __tablename__ = "medical_document"
    __table_args__ = (
        UniqueConstraint("document_number", name="uq_medical_document_number"),
        UniqueConstraint("supersedes_id", name="uq_medical_document_supersedes"),
        UniqueConstraint(
            "document_id", "visit_id", "kind", name="uq_medical_document_version_parent"
        ),
        ForeignKeyConstraint(
            ["supersedes_id", "visit_id", "kind"],
            [
                "medical_document.document_id",
                "medical_document.visit_id",
                "medical_document.kind",
            ],
            name="fk_medical_document_previous_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "kind COLLATE utf8mb4_bin IN ('extract', 'prescription', 'referral')",
            name="ck_medical_document_kind",
        ),
        CheckConstraint(
            "status COLLATE utf8mb4_bin IN ('draft', 'issued')",
            name="ck_medical_document_status",
        ),
        CheckConstraint(
            "supersedes_id IS NULL OR supersedes_id <> document_id",
            name="ck_medical_document_not_self",
        ),
        CheckConstraint(
            "status <> 'issued' OR (author_doctor_id IS NOT NULL "
            "AND document_number IS NOT NULL "
            "AND REGEXP_LIKE(document_number, '[^[:space:]]') "
            "AND issued_at IS NOT NULL AND file_ref IS NOT NULL "
            "AND REGEXP_LIKE(file_ref, '[^[:space:]]'))",
            name="ck_medical_document_issued_fields",
        ),
    )

    document_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    visit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "visit.visit_id", name="fk_medical_document_visit", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    author_doctor_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(
            "doctor.doctor_id", name="fk_medical_document_author", ondelete="RESTRICT"
        ),
    )
    supersedes_id: Mapped[int | None] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    document_number: Mapped[str | None] = mapped_column(String(64))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime)
    file_ref: Mapped[str | None] = mapped_column(String(512))
    signature_ref: Mapped[str | None] = mapped_column(String(512))


class Review(Base):
    __tablename__ = "review"
    __table_args__ = (
        UniqueConstraint("visit_id", name="uq_review_visit"),
        CheckConstraint(
            "rating IS NULL OR rating BETWEEN 1 AND 5", name="ck_review_rating"
        ),
    )

    review_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    visit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("visit.visit_id", name="fk_review_visit", ondelete="RESTRICT"),
        nullable=False,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class DeletionOperation(Base):
    __tablename__ = "deletion_operation"
    __table_args__ = (
        CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('prepared', 'files_pending', 'failed', 'completed')",
            name="ck_deletion_operation_status",
        ),
        CheckConstraint(
            "status <> 'failed' OR (error_message IS NOT NULL "
            "AND REGEXP_LIKE(error_message, '[^[:space:]]'))",
            name="ck_deletion_operation_failed_error",
        ),
    )

    operation_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    selected_set: Mapped[dict] = mapped_column(JSON, nullable=False)
    file_refs: Mapped[list] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
