"""Password login, first-password change, and session revocation."""

import ipaddress
import socket

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import (
    AuthError,
    FullPrincipal,
    SessionPrincipal,
    require_origin,
)
from clinic_api.modules.access.login_limits import (
    clear_failures,
    lock_login,
    pair_key,
    record_failure,
)
from clinic_api.modules.access.models import AuthSession, UserAccount
from clinic_api.modules.access.passwords import hash_password, verify_password
from clinic_api.modules.access.sessions import (
    issue_session,
    resolve_session,
    token_hash,
    utc_now,
)

router = APIRouter()
_NO_STORE = {"Cache-Control": "no-store"}
# A fixed, synthetic Argon2id digest equalizes the expensive verify path for
# unknown and inactive accounts. It is not a usable account credential.
_DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$oGVCpaWzollSazCAlOTMHQ"
    "$vq9HfwyxoLXPclb6WVYmQBZGGnwjF3n++oY9inhcqts"
)


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    login: str
    password: str


class PasswordChangeInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    current_password: str
    new_password: str


def _require_origin(request: Request) -> None:
    require_origin(request)


def _set_cookie(response: Response, token: str, request: Request) -> None:
    response.set_cookie(
        key="clinic_session",
        value=token,
        max_age=1800,
        httponly=True,
        secure=request.app.state.settings.public_origin.startswith("https://"),
        samesite="strict",
        path="/",
    )


def _login_address(request: Request) -> str:
    peer = request.client.host if request.client else None
    if peer is None:
        raise AuthError(503, "login_peer_unavailable", "Вход временно недоступен")
    proxy_host = request.app.state.settings.trusted_proxy_host
    if proxy_host is None:
        if request.headers.get("x-forwarded-for"):
            raise AuthError(403, "untrusted_proxy", "Доступ запрещён")
        return str(ipaddress.ip_address(peer))
    try:
        proxy_address = socket.gethostbyname(proxy_host)
        if ipaddress.ip_address(peer) != ipaddress.ip_address(proxy_address):
            raise AuthError(403, "untrusted_proxy", "Доступ запрещён")
        address = request.headers.get("x-forwarded-for", "")
        if "," in address:
            raise ValueError("multiple forwarded addresses")
        return str(ipaddress.ip_address(address))
    except AuthError:
        raise
    except (OSError, ValueError) as exc:
        raise AuthError(
            503, "login_address_unavailable", "Вход временно недоступен"
        ) from exc


@router.post("/login")
def login(data: LoginInput, request: Request) -> JSONResponse:
    _require_origin(request)
    secret = request.app.state.settings.login_limit_key
    key = (
        pair_key(secret.get_secret_value(), data.login.strip(), _login_address(request))
        if secret is not None
        else None
    )
    try:
        with Session(request.app.state.engine) as db, db.begin():
            if key is not None:
                lock_login(db, key)
            user = db.scalar(
                select(UserAccount).where(UserAccount.login == data.login.strip())
            )
            candidate_hash = (
                user.password_hash
                if user is not None and user.is_active
                else _DUMMY_PASSWORD_HASH
            )
            password_valid = verify_password(data.password, candidate_hash)
            invalid = user is None or not user.is_active or not password_valid
            if invalid:
                if key is not None:
                    record_failure(db, key)
            else:
                if key is not None:
                    clear_failures(db, key)
                token = issue_session(db, user.user_id, utc_now())
                role = user.role
                needs_change = bool(user.must_change_initial_password)
    except AuthError:
        raise
    except Exception as exc:
        if key is not None:
            raise AuthError(
                503, "login_limit_unavailable", "Вход временно недоступен"
            ) from exc
        raise
    if invalid:
        raise AuthError(401, "invalid_credentials", "Неверный логин или пароль")
    response = JSONResponse(
        content={
            "role": role,
            "next_step": "change_password" if needs_change else "account",
        },
        headers=_NO_STORE,
    )
    _set_cookie(response, token, request)
    return response


@router.get("/session")
def session_status(principal: SessionPrincipal) -> JSONResponse:
    return JSONResponse(
        content={
            "role": principal.role,
            "must_change_initial_password": principal.must_change_initial_password,
        },
        headers=_NO_STORE,
    )


@router.get("/me")
def current_user(principal: FullPrincipal) -> JSONResponse:
    return JSONResponse(
        content={"user_id": principal.user_id, "role": principal.role},
        headers=_NO_STORE,
    )


@router.post("/change-initial-password")
def change_initial_password(
    data: PasswordChangeInput,
    request: Request,
    principal: SessionPrincipal,
) -> Response:
    _require_origin(request)
    if (
        principal.role not in {"doctor", "admin"}
        or not principal.must_change_initial_password
    ):
        raise AuthError(
            403, "password_change_not_required", "Смена начального пароля недоступна"
        )
    if not data.new_password or data.new_password == data.current_password:
        raise AuthError(400, "invalid_password_change", "Проверьте новый пароль")
    now = utc_now()
    with Session(request.app.state.engine) as db, db.begin():
        auth = db.scalar(
            select(AuthSession)
            .where(AuthSession.session_id == principal.session_id)
            .with_for_update()
        )
        user = db.scalar(
            select(UserAccount)
            .where(UserAccount.user_id == principal.user_id)
            .with_for_update()
        )
        if (
            auth is None
            or user is None
            or auth.token_hash != token_hash(request.cookies.get("clinic_session", ""))
            or auth.revoked_at is not None
            or auth.expires_at <= now
            or not user.is_active
        ):
            raise AuthError(401, "session_required", "Требуется вход")
        if not user.must_change_initial_password or not verify_password(
            data.current_password, user.password_hash
        ):
            raise AuthError(400, "invalid_password_change", "Проверьте текущий пароль")
        user.password_hash = hash_password(data.new_password)
        user.must_change_initial_password = False
        auth.revoked_at = now
        token = issue_session(db, user.user_id, now)
    response = Response(status_code=204, headers=_NO_STORE)
    _set_cookie(response, token, request)
    return response


@router.post("/logout")
def logout(request: Request) -> Response:
    _require_origin(request)
    now = utc_now()
    with Session(request.app.state.engine) as db, db.begin():
        principal = resolve_session(db, request.cookies.get("clinic_session"), now)
        if principal is not None:
            auth = db.get(AuthSession, principal.session_id)
            if auth is not None:
                auth.revoked_at = now
    response = Response(status_code=204, headers=_NO_STORE)
    response.delete_cookie("clinic_session", path="/", samesite="strict")
    return response
