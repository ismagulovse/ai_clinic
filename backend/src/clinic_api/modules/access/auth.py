"""Reusable identity dependencies; object permissions belong to TASK-009."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from clinic_api.modules.access.sessions import Principal, resolve_session, utc_now


class AuthError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def auth_error_handler(_request: Request, error: AuthError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content={"error": {"code": error.code, "message": error.message}},
        headers={
            "Cache-Control": "no-store",
            **({"Retry-After": "600"} if error.status_code == 429 else {}),
        },
    )


def require_session(request: Request) -> Principal:
    with Session(request.app.state.engine) as db:
        principal = resolve_session(
            db, request.cookies.get("clinic_session"), utc_now()
        )
    if principal is None:
        raise AuthError(401, "session_required", "Требуется вход")
    return principal


SessionPrincipal = Annotated[Principal, Depends(require_session)]


def require_full_session(principal: SessionPrincipal) -> Principal:
    if principal.must_change_initial_password:
        raise AuthError(403, "password_change_required", "Сначала смените пароль")
    return principal


FullPrincipal = Annotated[Principal, Depends(require_full_session)]


def require_origin(request: Request) -> None:
    if request.headers.get("origin") != request.app.state.settings.public_origin:
        raise AuthError(403, "origin_forbidden", "Недопустимый источник запроса")
