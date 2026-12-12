"""Parse the teaching laboratory template without creating medical results."""

import csv
import hashlib
import io
import zipfile
from datetime import datetime
from decimal import Decimal, InvalidOperation
from itertools import islice
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from clinic_api.modules.access.sessions import utc_now
from clinic_api.modules.imports.models import ImportBatch, ImportRow

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_DATA_ROWS = 10_000
HEADERS = (
    "Номер пациента",
    "ФИО пациента",
    "Дата и время приёма",
    "ФИО врача",
    "Код услуги",
    "Результат",
    "Единица измерения",
    "Дата анализа",
    "Номер полиса",
)
REQUIRED = HEADERS[:-1]


class LabFileError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message


def _as_text(value: object, column: int) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        if column == 7:
            return value.strftime("%Y-%m-%d")
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value)


def _read_rows(name: str, content: bytes) -> list[list[str]]:
    suffix = Path(name).suffix.casefold()
    if suffix == ".csv":
        try:
            sample = content.decode("utf-8-sig")
            dialect = csv.Sniffer().sniff(sample[:4096], delimiters=",;")
            return [
                list(row)
                for row in islice(
                    csv.reader(io.StringIO(sample), dialect), MAX_DATA_ROWS + 2
                )
            ]
        except (UnicodeError, csv.Error) as exc:
            raise LabFileError("invalid_format", "Неверный формат CSV") from exc
    if suffix == ".xlsx":
        if not zipfile.is_zipfile(io.BytesIO(content)):
            raise LabFileError("invalid_format", "Неверный формат Excel")
        try:
            workbook = load_workbook(
                io.BytesIO(content), read_only=True, data_only=True
            )
            try:
                return [
                    [_as_text(cell, column) for column, cell in enumerate(row)]
                    for row in islice(
                        workbook.active.iter_rows(values_only=True), MAX_DATA_ROWS + 2
                    )
                ]
            finally:
                workbook.close()
        except Exception as exc:
            raise LabFileError("invalid_format", "Неверный формат Excel") from exc
    raise LabFileError("unsupported_format", "Поддерживаются CSV и XLSX")


def _row_error(raw: dict[str, str]) -> str | None:
    for key in REQUIRED:
        if not raw[key].strip():
            return f"Не заполнено поле: {key}"
    try:
        visit_date = datetime.strptime(
            raw["Дата и время приёма"], "%Y-%m-%d %H:%M"
        )
        if visit_date.strftime("%Y-%m-%d %H:%M") != raw["Дата и время приёма"]:
            raise ValueError()
    except ValueError:
        return "Неверная дата и время приёма"
    try:
        analysis_date = datetime.strptime(raw["Дата анализа"], "%Y-%m-%d")
        if analysis_date.strftime("%Y-%m-%d") != raw["Дата анализа"]:
            raise ValueError()
    except ValueError:
        return "Неверная дата анализа"
    try:
        value = Decimal(raw["Результат"])
        if not value.is_finite():
            raise InvalidOperation()
    except InvalidOperation:
        return "Результат должен быть числом"
    return None


def parse_lab_file(
    name: str, content: bytes
) -> list[tuple[int, dict[str, str], str | None]]:
    if len(content) > MAX_FILE_BYTES:
        raise LabFileError("file_too_large", "Файл превышает 5 МиБ")
    if not content:
        raise LabFileError("invalid_format", "Файл пуст")
    rows = _read_rows(name, content)
    if not rows:
        raise LabFileError("invalid_header", "Отсутствует заголовок")
    columns = [field.strip() for field in rows[0]]
    if len(columns) != len(HEADERS) or tuple(columns) != HEADERS:
        raise LabFileError("invalid_header", "Неверные колонки файла")
    if len(rows) - 1 > MAX_DATA_ROWS:
        raise LabFileError("too_many_rows", "Файл содержит более 10 000 строк")
    parsed = []
    for line, cells in enumerate(rows[1:], start=2):
        if len(cells) != len(HEADERS):
            raw = {
                key: cells[index] if index < len(cells) else ""
                for index, key in enumerate(HEADERS)
            }
            extra_cells = cells[len(HEADERS) :]
            for index, value in enumerate(extra_cells, start=len(HEADERS) + 1):
                raw[f"__extra_field_{index}"] = value
            parsed.append((line, raw, "Неверное число полей"))
            continue
        raw = dict(zip(HEADERS, cells, strict=True))
        parsed.append((line, raw, _row_error(raw)))
    return parsed


def save_lab_file(
    db: Session, *, name: str, content: bytes, uploaded_by: int
) -> tuple[int, int, list[dict[str, object]]]:
    parsed = parse_lab_file(name, content)
    row_errors = [
        {"row_number": line, "message": error}
        for line, _, error in parsed
        if error is not None
    ]
    errors = len(row_errors)
    batch = ImportBatch(
        uploaded_by=uploaded_by,
        file_name=Path(name).name[:255],
        file_sha256=hashlib.sha256(content).hexdigest(),
        uploaded_at=utc_now(),
        status="partial"
        if 0 < errors < len(parsed)
        else "failed"
        if errors
        else "completed",
    )
    db.add(batch)
    db.flush()
    for line, raw, error in parsed:
        db.add(
            ImportRow(
                batch_id=batch.batch_id,
                row_number=line,
                raw_payload=raw,
                status="error" if error else "pending",
                error_message=error,
            )
        )
    db.flush()
    return batch.batch_id, len(parsed) - errors, row_errors
