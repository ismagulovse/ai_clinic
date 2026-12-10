"""Exercise the consent API and transaction against an isolated SQL database."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from clinic_api.database import Base
from clinic_api.main import create_app
from clinic_api.modules.access.consents.catalog import CATALOG
from clinic_api.modules.access.models import (
    AuthSession,
    ConsentForm,
    Patient,
    PatientConsent,
    UserAccount,
)
from clinic_api.modules.access.sessions import token_hash, utc_now
from clinic_api.settings import Settings


@compiles(BigInteger, "sqlite")
def _sqlite_bigint(_type, _compiler, **_kwargs):
    return "INTEGER"


def test_patient_consent_api_is_private_idempotent_and_revision_aware():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        db.add_all(
            [
                UserAccount(
                    user_id=1, login="patient", password_hash="unused", role="patient"
                ),
                UserAccount(
                    user_id=2, login="doctor", password_hash="unused", role="doctor"
                ),
                Patient(
                    patient_id=10,
                    user_id=1,
                    patient_number="P10",
                    full_name="Test",
                    birth_date=date(2000, 1, 1),
                ),
                AuthSession(
                    session_id=1,
                    user_id=1,
                    token_hash=token_hash("patient-token"),
                    created_at=utc_now(),
                    expires_at=utc_now() + timedelta(minutes=30),
                ),
                AuthSession(
                    session_id=2,
                    user_id=2,
                    token_hash=token_hash("doctor-token"),
                    created_at=utc_now(),
                    expires_at=utc_now() + timedelta(minutes=30),
                ),
            ]
        )
        db.add_all(
            [
                ConsentForm(
                    consent_form_id=index,
                    document_number=item.number,
                    version=item.version,
                    title=item.title,
                    document_ref=item.ref,
                    effective_from=item.effective_from,
                    is_required=True,
                )
                for index, item in enumerate(CATALOG, start=1)
            ]
        )
    settings = Settings(database_url="mysql+pymysql://unused:unused@localhost/unused")
    app = create_app(settings)
    app.state.engine.dispose()
    app.state.engine = engine
    with TestClient(app) as client:
        assert client.get("/api/access/consents/status").status_code == 401
        client.cookies.set("clinic_session", "doctor-token")
        assert client.get("/api/access/consents/status").status_code == 403
        client.cookies.set("clinic_session", "patient-token")
        status = client.get("/api/access/consents/status")
        assert status.status_code == 200
        assert [item["id"] for item in status.json()["missing"]] == [1, 2, 3]
        url = "/api/access/consents"
        origin = {"Origin": settings.public_origin}
        assert client.post(url, json={"document_ids": [1, 2, 3]}).status_code == 403
        assert (
            client.post(url, headers=origin, json={"document_ids": [1, 2]}).status_code
            == 400
        )
        assert (
            client.post(
                url, headers=origin, json={"document_ids": [1, 2, 4]}
            ).status_code
            == 409
        )
        assert (
            client.post(
                url, headers=origin, json={"document_ids": [1, 2, 3], "patient_id": 99}
            ).status_code
            == 400
        )
        with Session(engine) as db:
            assert db.query(PatientConsent).count() == 0
        assert (
            client.post(
                url, headers=origin, json={"document_ids": [1, 2, 3]}
            ).status_code
            == 200
        )
        with Session(engine) as db:
            original = db.scalars(
                select(PatientConsent).order_by(PatientConsent.consent_form_id)
            ).all()
            assert len(original) == 3
            assert {row.patient_id for row in original} == {10}
            first_times = [row.signed_at for row in original]
            first_evidence = [row.evidence_ref for row in original]
        assert (
            client.post(
                url, headers=origin, json={"document_ids": [3, 2, 1]}
            ).status_code
            == 200
        )
        with Session(engine) as db:
            repeated = db.scalars(
                select(PatientConsent).order_by(PatientConsent.consent_form_id)
            ).all()
            assert [row.signed_at for row in repeated] == first_times
            assert [row.evidence_ref for row in repeated] == first_evidence
        with Session(engine) as db, db.begin():
            db.add(
                ConsentForm(
                    consent_form_id=4,
                    document_number=CATALOG[0].number,
                    version="v2",
                    title=CATALOG[0].title,
                    document_ref=CATALOG[0].ref,
                    effective_from=date(2026, 12, 1),
                    is_required=True,
                )
            )
        changed = client.get("/api/access/consents/status")
        assert [item["id"] for item in changed.json()["missing"]] == [4]
        assert (
            client.post(
                url, headers=origin, json={"document_ids": [1, 2, 3]}
            ).status_code
            == 409
        )
        assert (
            client.post(
                url, headers=origin, json={"document_ids": [4, 2, 3]}
            ).status_code
            == 200
        )
        assert client.get("/api/access/consents/status").json()["complete"] is True
    engine.dispose()
