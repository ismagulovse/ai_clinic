"""Shared, atomic failed-login counter for the current API."""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.engine import Engine

from clinic_api.modules.access.auth import AuthError


def pair_key(secret: str, login: str, address: str) -> str:
    return hmac.new(
        secret.encode(), f"{login}\0{address}".encode(), hashlib.sha256
    ).hexdigest()


def check_login(engine: Engine, secret: str, login: str, address: str) -> str:
    key = pair_key(secret, login, address)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        with engine.begin() as db:
            row = db.execute(
                text(
                    "SELECT failures, window_start FROM login_failure "
                    "WHERE pair_key=:key FOR UPDATE"
                ),
                {"key": key},
            ).first()
            if (
                row
                and row.window_start > now - timedelta(seconds=600)
                and row.failures >= 10
            ):
                raise AuthError(429, "login_rate_limited", "Повторите попытку позже")
    except AuthError:
        raise
    except Exception as exc:
        raise AuthError(
            503, "login_limit_unavailable", "Вход временно недоступен"
        ) from exc
    return key


def record_failure(engine: Engine, key: str) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        with engine.begin() as db:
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
                        "UPDATE login_failure SET failures=1, window_start=:now "
                        "WHERE pair_key=:key"
                    ),
                    {"key": key, "now": now},
                )
            else:
                if row.failures >= 10:
                    raise AuthError(
                        429, "login_rate_limited", "Повторите попытку позже"
                    )
                db.execute(
                    text(
                        "UPDATE login_failure SET failures=failures+1 "
                        "WHERE pair_key=:key"
                    ),
                    {"key": key},
                )
    except AuthError:
        raise
    except Exception as exc:
        raise AuthError(
            503, "login_limit_unavailable", "Вход временно недоступен"
        ) from exc


def clear_failures(engine: Engine, key: str) -> None:
    try:
        with engine.begin() as db:
            db.execute(
                text("DELETE FROM login_failure WHERE pair_key=:key"), {"key": key}
            )
    except Exception as exc:
        raise AuthError(
            503, "login_limit_unavailable", "Вход временно недоступен"
        ) from exc
