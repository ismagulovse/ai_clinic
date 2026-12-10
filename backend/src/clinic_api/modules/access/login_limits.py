"""Serialize login attempts for one login/address pair in MySQL."""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import AuthError


def pair_key(secret: str, login: str, address: str) -> str:
    return hmac.new(
        secret.encode(), f"{login}\0{address}".encode(), hashlib.sha256
    ).hexdigest()


def lock_login(db: Session, key: str) -> None:
    """Hold the counter row lock until password verification commits."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.execute(
        text(
            "INSERT INTO login_failure (pair_key, failures, window_start) "
            "VALUES (:key, 0, :now) ON DUPLICATE KEY UPDATE pair_key=pair_key"
        ),
        {"key": key, "now": now},
    )
    row = db.execute(
        text(
            "SELECT failures, window_start FROM login_failure "
            "WHERE pair_key=:key FOR UPDATE"
        ),
        {"key": key},
    ).one()
    if row.window_start <= now - timedelta(seconds=600):
        db.execute(
            text(
                "UPDATE login_failure SET failures=0, window_start=:now "
                "WHERE pair_key=:key"
            ),
            {"key": key, "now": now},
        )
    elif row.failures >= 10:
        raise AuthError(429, "login_rate_limited", "Повторите попытку позже")


def record_failure(db: Session, key: str) -> None:
    db.execute(
        text("UPDATE login_failure SET failures=failures+1 WHERE pair_key=:key"),
        {"key": key},
    )


def clear_failures(db: Session, key: str) -> None:
    db.execute(text("DELETE FROM login_failure WHERE pair_key=:key"), {"key": key})
