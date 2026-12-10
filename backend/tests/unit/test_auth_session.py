"""Session metadata and revocation rules without a live database."""

from datetime import timedelta

from sqlalchemy import CheckConstraint, UniqueConstraint

from clinic_api.models import Base
from clinic_api.modules.access.sessions import SESSION_LIFETIME, token_hash


def test_auth_session_schema_contains_only_token_fingerprint() -> None:
    table = Base.metadata.tables["auth_session"]
    assert {
        "session_id",
        "user_id",
        "token_hash",
        "created_at",
        "expires_at",
        "revoked_at",
    } == set(table.c.keys())
    assert "token" not in table.c
    assert any(
        isinstance(item, UniqueConstraint) and item.name == "uq_auth_session_token_hash"
        for item in table.constraints
    )
    assert any(
        isinstance(item, CheckConstraint) and item.name == "ck_auth_session_expiry"
        for item in table.constraints
    )


def test_session_token_hash_and_lifetime() -> None:
    assert len(token_hash("example")) == 64
    assert token_hash("example") != "example"
    assert SESSION_LIFETIME == timedelta(minutes=30)
