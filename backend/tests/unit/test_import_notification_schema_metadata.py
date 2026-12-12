"""TASK-053 contract independent of a live MySQL connection."""

from sqlalchemy import CheckConstraint, UniqueConstraint

from clinic_api.models import Base


def _named_constraint(table: str, name: str):
    return next(c for c in Base.metadata.tables[table].constraints if c.name == name)


def test_three_owned_tables_and_linear_migration_contract():
    tables = Base.metadata.tables
    assert {"import_batch", "import_row", "notification"} <= tables.keys()
    for name in ("import_batch", "import_row", "notification"):
        assert tables[name].metadata is Base.metadata
    assert tables["import_batch"].c.file_sha256.nullable is False
    assert tables["import_row"].c.result_id.nullable is True
    assert tables["notification"].c.recipient_contact.nullable is True
    assert tables["notification"].c.attempt_count.server_default.arg.text == "0"
    assert tables["notification"].c.event_key.type.collation == "utf8mb4_0900_bin"


def test_unique_keys_and_restrict_foreign_keys():
    batch = Base.metadata.tables["import_batch"]
    row = Base.metadata.tables["import_row"]
    notification = Base.metadata.tables["notification"]
    assert not any(
        isinstance(c, UniqueConstraint) and "file_sha256" in c.columns
        for c in batch.constraints
    )
    assert [
        c.name
        for c in _named_constraint("import_row", "uq_import_row_batch_number").columns
    ] == ["batch_id", "row_number"]
    assert not any(
        isinstance(c, UniqueConstraint) and "result_id" in c.columns
        for c in row.constraints
    )
    assert [
        c.name
        for c in _named_constraint("notification", "uq_notification_event_key").columns
    ] == ["event_key"]
    for table in (batch, row, notification):
        assert all(fk.ondelete == "RESTRICT" for fk in table.foreign_key_constraints)


def test_status_xor_and_attempt_checks_present():
    expected = {
        "import_batch": {"ck_import_batch_status"},
        "import_row": {"ck_import_row_status", "ck_import_row_number"},
        "notification": {
            "ck_notification_status",
            "ck_notification_subject_xor",
            "ck_notification_attempt_count",
            "ck_notification_sent_at",
        },
    }
    for table, names in expected.items():
        assert names <= {
            c.name
            for c in Base.metadata.tables[table].constraints
            if isinstance(c, CheckConstraint)
        }
    for table in ("import_batch", "import_row", "notification"):
        check = _named_constraint(table, f"ck_{table}_status")
        assert "COLLATE utf8mb4_bin" in str(check.sqltext)
