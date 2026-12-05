"""Consent version selection and immutable seed on a dedicated live MySQL."""

import os
from dataclasses import replace
from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DBAPIError

from clinic_api.main import create_app
from clinic_api.modules.access.consents import seed as consent_seed
from clinic_api.modules.access.consents import service as consent_service
from clinic_api.modules.access.consents.catalog import (
    CATALOG,
    ConsentCatalogError,
    load_text,
)
from clinic_api.modules.access.consents.seed import ConsentSeedConflict, seed_consents
from clinic_api.modules.access.consents.service import (
    ConsentDocumentsUnavailable,
    current_documents,
    document_by_id,
)
from clinic_api.settings import Settings
from clinic_api.settings import TestSettings as DatabaseTestSettings

pytestmark = pytest.mark.integration
FUTURE_REF = "sha256:8183143707332e0792ebc50066a7d6b6d8342d604ab25085c108bb25218b6075"


@pytest.fixture
def consent_db():
    if os.getenv("TASK003_DEDICATED_TEST_DB") != "1":
        pytest.fail("Set TASK003_DEDICATED_TEST_DB=1 for an empty disposable *_test DB")
    settings = DatabaseTestSettings()
    url = settings.test_database_url.get_secret_value()
    engine = create_engine(url)
    if inspect(engine).get_table_names():
        engine.dispose()
        pytest.fail("Dedicated TASK-003 test DB must be empty")
    config = Config("alembic.ini")
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        with engine.begin() as connection:
            seed_consents(connection)
        yield engine, url
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
            try:
                for table in reversed(inspect(engine).get_table_names()):
                    connection.exec_driver_sql(f"DROP TABLE IF EXISTS `{table}`")
            finally:
                connection.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
        engine.dispose()


def test_seed_is_idempotent_and_rejects_replacing_existing_revision(
    consent_db, monkeypatch
):
    engine, _ = consent_db
    with engine.begin() as connection:
        rows = connection.execute(
            text(
                "SELECT consent_form_id, document_number, document_ref "
                "FROM consent_form ORDER BY consent_form_id"
            )
        ).all()
        assert len(rows) == 3
        old_id, old_number, old_ref = rows[0]
        old_text = load_text(old_ref)
        seed_consents(connection)
        count = connection.execute(
            text("SELECT COUNT(*) FROM consent_form")
        ).scalar_one()
        assert count == 3
        monkeypatch.setattr(
            consent_seed,
            "CATALOG",
            (replace(CATALOG[0], title="changed"), *CATALOG[1:]),
        )
        with pytest.raises(ConsentSeedConflict):
            seed_consents(connection)
        assert load_text(old_ref) == old_text
        assert old_number == CATALOG[0].number


def test_published_row_cannot_change_to_another_valid_text_or_be_deleted(consent_db):
    engine, _ = consent_db
    with engine.begin() as connection:
        old_id = connection.execute(
            text(
                "SELECT consent_form_id FROM consent_form "
                "WHERE document_number='123/2021'"
            )
        ).scalar_one()
    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE consent_form SET document_ref=:ref "
                    "WHERE consent_form_id=:id"
                ),
                {"ref": FUTURE_REF, "id": old_id},
            )
    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM consent_form WHERE consent_form_id=:id"),
                {"id": old_id},
            )
    with engine.begin() as connection:
        assert document_by_id(connection, old_id).text == load_text(CATALOG[0].ref)


def test_future_revision_preserves_old_id_and_text(consent_db):
    engine, _ = consent_db
    assert "редакция v2" in load_text(FUTURE_REF)
    with engine.begin() as connection:
        before = current_documents(connection, date(2026, 12, 5))
        assert len(before) == 3
        old = before[0]
        new_id = connection.execute(
            text(
                "INSERT INTO consent_form "
                "(document_number,version,title,document_ref,"
                "effective_from,is_required) "
                "VALUES (:number,'v2',:title,:ref,'2099-01-01',1)"
            ),
            {"number": old.number, "title": old.title, "ref": FUTURE_REF},
        ).lastrowid
        assert current_documents(connection, date(2098, 12, 31))[0].id == old.id
        assert current_documents(connection, date(2099, 1, 1))[0].id == new_id
        assert document_by_id(connection, old.id).text == old.text
        assert document_by_id(connection, new_id).text != old.text
        connection.execute(
            text(
                "INSERT INTO consent_form "
                "(document_number,version,title,document_ref,"
                "effective_from,is_required) "
                "VALUES (:number,'v3',:title,:ref,'2099-01-01',1)"
            ),
            {"number": old.number, "title": old.title, "ref": FUTURE_REF},
        )
        with pytest.raises(ConsentDocumentsUnavailable):
            current_documents(connection, date(2099, 1, 1))


def test_api_is_public_read_only_and_fails_closed_on_missing_text(
    consent_db, monkeypatch
):
    _, url = consent_db
    client = TestClient(create_app(Settings(database_url=url)))
    listed = client.get("/api/access/consent-documents")
    assert listed.status_code == 200
    assert [item["number"] for item in listed.json()["documents"]] == [
        item.number for item in CATALOG
    ]
    assert listed.headers["cache-control"] == "no-store"
    old_id = listed.json()["documents"][0]["id"]
    detail = client.get(f"/api/access/consent-documents/{old_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == old_id
    assert "document_ref" not in detail.text
    assert "patient_consent" not in detail.text
    assert client.get("/api/access/consent-documents/999999").status_code == 404
    def unavailable_text(_ref: str) -> str:
        raise ConsentCatalogError("test unavailable text")

    monkeypatch.setattr(consent_service, "load_text", unavailable_text)
    broken = client.get("/api/access/consent-documents")
    assert broken.status_code == 503
    assert broken.json()["error"]["code"] == "consent_documents_unavailable"
    assert "sha256" not in broken.text and "Traceback" not in broken.text
    assert client.post("/api/access/consent-documents").status_code == 405
