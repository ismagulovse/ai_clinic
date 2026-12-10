"""Public read-only API for educational consent revisions."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import FullPrincipal, require_origin
from clinic_api.modules.access.consents.service import (
    ConsentDocumentNotFound,
    ConsentDocumentsUnavailable,
    current_documents,
    document_by_id,
)
from clinic_api.modules.access.consents.signing import (
    ConsentDocumentsChanged,
    ConsentsIncomplete,
    check_required_consents,
    own_patient_id,
    sign_current_consents,
)
from clinic_api.modules.access.dates import clinic_today
from clinic_api.modules.access.schemas import ConsentSigningInput

router = APIRouter()


def _summary(document) -> dict[str, int | str]:
    return {
        "id": document.id,
        "number": document.number,
        "version": document.version,
        "title": document.title,
    }


def _unavailable() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "error": {
                "code": "consent_documents_unavailable",
                "message": "Документы временно недоступны",
            }
        },
        headers={"Cache-Control": "no-store"},
    )


@router.get("/consent-documents")
def list_current_consents(request: Request) -> JSONResponse:
    try:
        with request.app.state.engine.connect() as connection:
            documents = current_documents(
                connection, clinic_today(request.app.state.settings.clinic_timezone)
            )
    except (ConsentDocumentsUnavailable, SQLAlchemyError):
        return _unavailable()
    return JSONResponse(
        content={"documents": [document.public() for document in documents]},
        headers={"Cache-Control": "no-store"},
    )


@router.get("/consent-documents/{document_id}")
def read_consent(document_id: int, request: Request) -> JSONResponse:
    try:
        with request.app.state.engine.connect() as connection:
            document = document_by_id(connection, document_id)
    except ConsentDocumentNotFound:
        return JSONResponse(
            status_code=404,
            content={
                "error": {
                    "code": "consent_document_not_found",
                    "message": "Документ не найден",
                }
            },
            headers={"Cache-Control": "no-store"},
        )
    except (ConsentDocumentsUnavailable, SQLAlchemyError):
        return _unavailable()
    return JSONResponse(
        content=document.public(), headers={"Cache-Control": "no-store"}
    )


@router.get("/consents/status")
def consent_status(request: Request, principal: FullPrincipal) -> JSONResponse:
    try:
        with Session(request.app.state.engine) as db:
            patient_id = own_patient_id(db, principal)
            check = check_required_consents(
                db, patient_id, clinic_today(request.app.state.settings.clinic_timezone)
            )
    except (ConsentDocumentsUnavailable, SQLAlchemyError):
        return _unavailable()
    return JSONResponse(
        content={
            "complete": check.complete,
            "missing": [_summary(item) for item in check.missing],
        },
        headers={"Cache-Control": "no-store"},
    )


@router.post("/consents")
def sign_consents(
    data: ConsentSigningInput, request: Request, principal: FullPrincipal
) -> JSONResponse:
    require_origin(request)
    try:
        with Session(request.app.state.engine) as db, db.begin():
            patient_id = own_patient_id(db, principal, lock=True)
            ids = sign_current_consents(
                db,
                patient_id,
                clinic_today(request.app.state.settings.clinic_timezone),
                data.document_ids,
            )
    except ConsentDocumentsChanged:
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "code": "consent_documents_changed",
                    "message": "Перечитайте документы",
                }
            },
            headers={"Cache-Control": "no-store"},
        )
    except ConsentsIncomplete as error:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "consents_incomplete",
                    "message": "Отметьте все документы",
                },
                "missing": [_summary(item) for item in error.missing],
            },
            headers={"Cache-Control": "no-store"},
        )
    except (ConsentDocumentsUnavailable, SQLAlchemyError):
        return _unavailable()
    return JSONResponse(
        content={"complete": True, "signed_document_ids": ids},
        headers={"Cache-Control": "no-store"},
    )
