"""Catalog behavior without a live MySQL server."""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, select, update
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from clinic_api.main import create_app
from clinic_api.modules.scheduling.catalog import (
    SERVICES,
    ServiceSeedConflict,
    get_service_by_code,
    seed_services,
)
from clinic_api.modules.scheduling.models import Service


@compiles(BigInteger, "sqlite")
def _sqlite_bigint(_type, _compiler, **_kwargs):
    return "INTEGER"


def _engine():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Service.__table__.create(engine)
    return engine


def test_seed_has_four_exact_rows_and_is_idempotent():
    engine = _engine()
    with engine.begin() as connection:
        seed_services(connection)
        first = connection.execute(
            select(
                Service.service_id,
                Service.code,
                Service.name,
                Service.kind,
                Service.default_analyte_code,
            ).order_by(Service.code)
        ).all()
        seed_services(connection)
        second = connection.execute(
            select(
                Service.service_id,
                Service.code,
                Service.name,
                Service.kind,
                Service.default_analyte_code,
            ).order_by(Service.code)
        ).all()
    assert first == second
    assert [
        (row.code, row.name, row.kind, row.default_analyte_code) for row in first
    ] == sorted(SERVICES)
    engine.dispose()


def test_seed_conflict_rolls_back_all_new_rows():
    engine = _engine()
    with engine.begin() as connection:
        connection.execute(
            Service.__table__.insert().values(code="HB", name="Other", kind="analysis")
        )
    try:
        with engine.begin() as connection:
            seed_services(connection)
    except ServiceSeedConflict:
        pass
    else:
        raise AssertionError("Conflicting stable service must fail")
    with engine.connect() as connection:
        assert connection.execute(select(Service.code)).scalars().all() == ["HB"]
    engine.dispose()


def test_archived_bundled_code_is_a_conflict():
    engine = _engine()
    with engine.begin() as connection:
        seed_services(connection)
        connection.execute(
            update(Service)
            .where(Service.code == "HB")
            .values(archived_at=datetime(2026, 12, 5, 10, 0))
        )
    try:
        with engine.begin() as connection:
            seed_services(connection)
    except ServiceSeedConflict:
        pass
    else:
        raise AssertionError("Archived bundled service must not be silently skipped")
    engine.dispose()


def test_read_only_lookup_and_public_list():
    engine = _engine()
    with engine.begin() as connection:
        seed_services(connection)
        connection.execute(
            update(Service)
            .where(Service.code == "GLU")
            .values(archived_at=datetime(2026, 12, 5, 10, 0))
        )
    with Session(engine) as session:
        assert get_service_by_code(session, "HB").code == "HB"
        assert get_service_by_code(session, "hb") is None
        assert get_service_by_code(session, "MISSING") is None
        assert get_service_by_code(session, "GLU") is None
        assert len(session.new) == 0
        assert len(session.dirty) == 0
    app = create_app()
    app.state.engine.dispose()
    app.state.engine = engine
    with TestClient(app) as client:
        response = client.get("/api/scheduling/services")
        assert response.status_code == 200
        assert response.json() == [
            {"code": code, "name": name, "kind": kind, "default_analyte_code": analyte}
            for code, name, kind, analyte in sorted(SERVICES)
            if code != "GLU"
        ]
        assert client.post("/api/scheduling/services").status_code == 405
    engine.dispose()


def test_lookup_does_not_flush_pending_unknown_service():
    engine = _engine()
    with Session(engine) as session:
        pending = Service(code="MISSING", name="Pending", kind="analysis")
        session.add(pending)
        assert get_service_by_code(session, "MISSING") is None
        assert pending in session.new
        assert pending.service_id is None
        session.rollback()
    with Session(engine) as session:
        assert get_service_by_code(session, "MISSING") is None
    engine.dispose()


def test_catalog_database_error_is_safe():
    engine = _engine()
    app = create_app()
    app.state.engine.dispose()
    app.state.engine = engine
    Service.__table__.drop(engine)
    with TestClient(app) as client:
        response = client.get("/api/scheduling/services")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_catalog_unavailable"
    assert "sqlite" not in response.text.lower()
    engine.dispose()
