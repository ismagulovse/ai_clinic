"""Server-side revocable cookie sessions."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import AuthSession, UserAccount

SESSION_LIFETIME = timedelta(minutes=30)


def utc_now() -> datetime:
    """Return naive UTC for MySQL DATETIME roundtrips."""
    return datetime.now(UTC).replace(tzinfo=None)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Principal:
    session_id: int
    user_id: int
    role: str
    must_change_initial_password: bool


def issue_session(db: Session, user_id: int, now: datetime) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            user_id=user_id,
            token_hash=token_hash(token),
            created_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
    )
    db.flush()
    return token


def resolve_session(db: Session, token: str | None, now: datetime) -> Principal | None:
    if not token:
        return None
    row = db.execute(
        select(AuthSession, UserAccount)
        .join(UserAccount, UserAccount.user_id == AuthSession.user_id)
        .where(AuthSession.token_hash == token_hash(token))
    ).one_or_none()
    if row is None:
        return None
    auth, user = row
    if auth.revoked_at is not None or auth.expires_at <= now or not user.is_active:
        return None
    return Principal(
        session_id=auth.session_id,
        user_id=user.user_id,
        role=user.role,
        must_change_initial_password=bool(user.must_change_initial_password),
    )


def revoke_session(db: Session, session_id: int, now: datetime) -> None:
    auth = db.get(AuthSession, session_id)
    if auth is not None and auth.revoked_at is None:
        auth.revoked_at = now
