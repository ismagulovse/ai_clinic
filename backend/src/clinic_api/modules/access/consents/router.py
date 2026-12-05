"""Public read-only API for educational consent revisions."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from clinic_api.modules.access.consents.service import (
    ConsentDocumentNotFound,
    ConsentDocumentsUnavailable,
    current_documents,
    document_by_id,
)
from clinic_api.modules.access.dates import clinic_today

router = APIRouter()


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
