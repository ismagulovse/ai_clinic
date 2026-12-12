"""Contract checks for the two teaching laboratory file formats."""

import csv
import io

import pytest
from openpyxl import Workbook

from clinic_api.modules.imports.lab_files import (
    HEADERS,
    MAX_DATA_ROWS,
    MAX_FILE_BYTES,
    LabFileError,
    parse_lab_file,
)


def _row() -> list[str]:
    return [
        "00123", "Тест Пациент", "2026-12-10 09:30", "Тест Врач", "LAB-1",
        "12.3400", "ммоль/л", "2026-12-10", "",
    ]


def test_csv_and_xlsx_keep_equal_values_and_leading_zeroes() -> None:
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    writer.writerow(HEADERS)
    writer.writerow(_row())
    csv_rows = parse_lab_file("lab.csv", csv_buffer.getvalue().encode())

    workbook = Workbook()
    workbook.active.append(list(HEADERS))
    workbook.active.append(_row())
    xlsx_buffer = io.BytesIO()
    workbook.save(xlsx_buffer)
    xlsx_rows = parse_lab_file("lab.xlsx", xlsx_buffer.getvalue())

    assert csv_rows == xlsx_rows
    assert csv_rows[0][0] == 2
    assert csv_rows[0][1]["Номер пациента"] == "00123"
    assert csv_rows[0][2] is None


def test_header_rejected_before_rows_and_bad_row_kept() -> None:
    with pytest.raises(LabFileError, match="Неверные колонки"):
        parse_lab_file("bad.csv", b"wrong,columns\n00123,abc\n")
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    writer.writerow(HEADERS)
    bad = _row()
    bad[2] = "bad date"
    writer.writerow(bad)
    parsed = parse_lab_file("bad.csv", csv_buffer.getvalue().encode())
    assert parsed[0][0] == 2
    assert parsed[0][1]["Дата и время приёма"] == "bad date"
    assert parsed[0][2] == "Неверная дата и время приёма"
    bad[2] = "2026-1-1 9:30"
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    writer.writerow(HEADERS)
    writer.writerow(bad)
    assert parse_lab_file("bad.csv", csv_buffer.getvalue().encode())[0][2] == (
        "Неверная дата и время приёма"
    )


def test_size_and_row_count_are_rejected_before_persistence() -> None:
    with pytest.raises(LabFileError) as large:
        parse_lab_file("lab.csv", b"x" * (MAX_FILE_BYTES + 1))
    assert large.value.code == "file_too_large"
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    writer.writerow(HEADERS)
    for _ in range(MAX_DATA_ROWS + 1):
        writer.writerow(_row())
    with pytest.raises(LabFileError) as too_many:
        parse_lab_file("lab.csv", csv_buffer.getvalue().encode())
    assert too_many.value.code == "too_many_rows"
