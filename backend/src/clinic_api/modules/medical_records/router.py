"""Owns visits, clinical records, and documents (future tasks)."""

from fastapi import APIRouter, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import AuthError, FullPrincipal
from clinic_api.modules.access.authorization import (
    AccessAction,
    AccessDenied,
    ResourceRef,
    require_access,
)
from clinic_api.modules.access.models import Patient
from clinic_api.modules.medical_records.admin_read import (
    patient_history,
    search_patients,
)

router = APIRouter(prefix="/api/medical-records", tags=["medical-records"])


def _guard(
    db: Session, principal: FullPrincipal, action: AccessAction, resource: ResourceRef
) -> None:
    try:
        require_access(db, principal, action, resource)
    except AccessDenied as exc:
        status = 404 if exc.code == "not_found" else 403
        raise AuthError(status, exc.code, "Ресурс недоступен") from None


@router.get("/admin/patients")
def admin_patient_search(
    request: Request,
    principal: FullPrincipal,
    q: str = Query(min_length=1, max_length=255),
):
    with Session(request.app.state.engine) as db:
        _guard(
            db, principal, "admin_read_card", ResourceRef("admin_card_collection", None)
        )
        result = search_patients(db, q)
    return JSONResponse(jsonable_encoder(result), headers={"Cache-Control": "no-store"})


@router.get("/admin/patients/{patient_id}")
def admin_patient_history(patient_id: int, request: Request, principal: FullPrincipal):
    with Session(request.app.state.engine) as db:
        _guard(db, principal, "admin_read_card", ResourceRef("patient", patient_id))
        patient = db.get(Patient, patient_id)
        if patient is None:
            raise AuthError(404, "not_found", "Ресурс недоступен")
        result = patient_history(db, patient)
    return JSONResponse(jsonable_encoder(result), headers={"Cache-Control": "no-store"})
