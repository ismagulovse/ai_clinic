"""Owns identity, consent, authentication, and authorization (future tasks)."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from clinic_api.errors import invalid_registration_response
from clinic_api.modules.access.auth_router import router as auth_router
from clinic_api.modules.access.consents.router import router as consent_router
from clinic_api.modules.access.dates import clinic_today
from clinic_api.modules.access.registration import register_patient
from clinic_api.modules.access.schemas import RegistrationCreated, RegistrationInput
from clinic_api.modules.access.staff_router import router as staff_router

router = APIRouter(prefix="/api/access", tags=["access"])


@router.post("/register", status_code=201, response_model=RegistrationCreated)
def register(data: RegistrationInput, request: Request):
    try:
        data.validate_for_today(
            clinic_today(request.app.state.settings.clinic_timezone)
        )
    except ValueError:
        return invalid_registration_response()

    try:
        with Session(request.app.state.engine) as session, session.begin():
            patient_number = register_patient(session, data)
    except IntegrityError as exc:
        if exc.orig.args[0] == 1062 and "uq_user_account_login" in str(
            exc.orig.args[1]
        ):
            return JSONResponse(
                status_code=409,
                content={
                    "error": {"code": "login_taken", "message": "Логин уже занят"}
                },
            )
        raise
    return RegistrationCreated(patient_number=patient_number)


router.include_router(consent_router)
router.include_router(auth_router)
router.include_router(staff_router)
