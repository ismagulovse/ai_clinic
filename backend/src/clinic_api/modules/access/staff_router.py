"""Admin-only staff collection endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import AuthError, FullPrincipal, require_origin
from clinic_api.modules.access.authorization import (
    AccessDenied,
    ResourceRef,
    require_access,
)
from clinic_api.modules.access.staff import create_staff, list_staff
from clinic_api.modules.access.staff_schemas import (
    StaffInput,
    StaffSettingsInput,
    StaffSettingsView,
    StaffView,
)
from clinic_api.modules.access.staff_settings import (
    StaffChangeConflict,
    change_staff_settings,
    get_staff_settings,
)
from clinic_api.modules.scheduling.doctor_services import UnknownService

router = APIRouter()
_NO_STORE = {"Cache-Control": "no-store"}


def _authorize(db: Session, principal: FullPrincipal) -> None:
    try:
        require_access(
            db, principal, "manage_staff", ResourceRef("staff_collection", None)
        )
    except AccessDenied:
        raise AuthError(403, "forbidden", "Доступ запрещён") from None


@router.post("/staff", status_code=201, response_model=StaffView)
def add_staff(data: StaffInput, request: Request, principal: FullPrincipal):
    require_origin(request)
    try:
        with Session(request.app.state.engine) as db, db.begin():
            _authorize(db, principal)
            result = create_staff(db, data)
    except IntegrityError as exc:
        if exc.orig.args[0] == 1062 and "uq_user_account_login" in str(
            exc.orig.args[1]
        ):
            raise AuthError(409, "login_taken", "Логин уже занят") from None
        raise
    return JSONResponse(status_code=201, content=result.model_dump(), headers=_NO_STORE)


@router.get("/staff", response_model=list[StaffView])
def get_staff(request: Request, principal: FullPrincipal):
    with Session(request.app.state.engine) as db:
        _authorize(db, principal)
        result = list_staff(db)
    return JSONResponse(
        content=[item.model_dump() for item in result], headers=_NO_STORE
    )


@router.get("/staff/{user_id}", response_model=StaffSettingsView)
def get_staff_detail(user_id: int, request: Request, principal: FullPrincipal):
    with Session(request.app.state.engine) as db:
        _authorize(db, principal)
        result = get_staff_settings(db, user_id)
    if result is None:
        raise AuthError(404, "staff_not_found", "Сотрудник не найден")
    return JSONResponse(content=result.model_dump(), headers=_NO_STORE)


@router.patch("/staff/{user_id}", response_model=StaffSettingsView)
def patch_staff_detail(
    user_id: int,
    data: StaffSettingsInput,
    request: Request,
    principal: FullPrincipal,
):
    require_origin(request)
    try:
        with Session(request.app.state.engine) as db, db.begin():
            _authorize(db, principal)
            result = change_staff_settings(db, user_id, data)
    except UnknownService:
        raise AuthError(400, "unknown_service", "Неизвестный код услуги") from None
    except StaffChangeConflict as exc:
        raise AuthError(409, exc.code, "Изменение сотрудника невозможно") from None
    if result is None:
        raise AuthError(404, "staff_not_found", "Сотрудник не найден")
    return JSONResponse(content=result.model_dump(), headers=_NO_STORE)
