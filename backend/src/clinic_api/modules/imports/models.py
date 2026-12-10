"""Persistent provenance for laboratory imports; processing is a later task."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from clinic_api.database import Base


class ImportBatch(Base):
    __tablename__ = "import_batch"
    __table_args__ = (
        CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('pending', 'completed', 'partial', 'failed')",
            name="ck_import_batch_status",
        ),
    )

    batch_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    uploaded_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "user_account.user_id", name="fk_import_batch_uploader", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)


class ImportRow(Base):
    __tablename__ = "import_row"
    __table_args__ = (
        UniqueConstraint("batch_id", "row_number", name="uq_import_row_batch_number"),
        CheckConstraint("`row_number` > 0", name="ck_import_row_number"),
        CheckConstraint(
            "status COLLATE utf8mb4_bin IN "
            "('pending', 'imported', 'duplicate', 'error', 'conflict')",
            name="ck_import_row_status",
        ),
        Index("ix_import_row_result_id", "result_id"),
    )

    row_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    batch_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "import_batch.batch_id", name="fk_import_row_batch", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    result_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(
            "lab_result.result_id", name="fk_import_row_result", ondelete="RESTRICT"
        ),
    )
