"""Full-session patient policy endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import AuthError, FullPrincipal, require_origin
from clinic_api.modules.access.authorization import (
    AccessDenied,
    ResourceRef,
    StorageUnavailable,
    require_access,
)
from clinic_api.modules.access.models import Patient
from clinic_api.modules.scheduling.models import InsurancePolicy
from clinic_api.modules.scheduling.policies import (
    InvalidPolicy,
    find_policy,
    normalize_policy,
)

router = APIRouter()
_HEADERS = {"Cache-Control": "no-store"}


class PolicyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy_type: str
    policy_number: str
    insurer_name: str


def _owner(db: Session, principal: FullPrincipal, action: str) -> int:
    try:
        require_access(db, principal, action, ResourceRef("policy_collection", None))
    except AccessDenied:
        raise AuthError(403, "role_forbidden", "Доступ запрещён") from None
    except StorageUnavailable:
        raise AuthError(
            503, "policy_unavailable", "Полисы временно недоступны"
        ) from None
    patient = db.scalar(select(Patient).where(Patient.user_id == principal.user_id))
    if patient is None:
        raise AuthError(403, "role_forbidden", "Доступ запрещён")
    return patient.patient_id


def _view(policy: InsurancePolicy) -> dict:
    return {
        "policy_id": policy.policy_id,
        "policy_type": policy.policy_type,
        "policy_number": policy.policy_number,
        "insurer_name": policy.insurer_name,
        "check_status": policy.check_status,
    }


def _invalid(error: InvalidPolicy) -> AuthError:
    messages = {
        "policy_type": "Выберите тип ОМС или ДМС",
        "policy_number": "Номер полиса должен содержать только цифры",
        "insurer_name": "Укажите страховую организацию",
    }
    return AuthError(400, "invalid_" + error.field, messages[error.field])


@router.get("/policies")
def list_policies(request: Request, principal: FullPrincipal):
    try:
        with Session(request.app.state.engine) as db:
            patient_id = _owner(db, principal, "read_policy")
            rows = db.scalars(
                select(InsurancePolicy)
                .where(InsurancePolicy.patient_id == patient_id)
                .order_by(InsurancePolicy.policy_id)
            ).all()
            return JSONResponse(
                content={"policies": [_view(row) for row in rows]}, headers=_HEADERS
            )
    except SQLAlchemyError:
        raise AuthError(
            503, "policy_unavailable", "Полисы временно недоступны"
        ) from None


@router.post("/policies")
def save_policy(data: PolicyInput, request: Request, principal: FullPrincipal):
    require_origin(request)
    try:
        policy_type, number, insurer = normalize_policy(
            data.policy_type, data.policy_number, data.insurer_name
        )
    except InvalidPolicy as error:
        raise _invalid(error) from None
    try:
        with Session(request.app.state.engine) as db, db.begin():
            patient_id = _owner(db, principal, "manage_policy")
            existing = find_policy(db, policy_type, number, insurer)
            if existing is not None:
                if existing.patient_id != patient_id:
                    raise AuthError(409, "policy_conflict", "Полис уже зарегистрирован")
                return JSONResponse(content=_view(existing), headers=_HEADERS)
            policy = InsurancePolicy(
                patient_id=patient_id,
                policy_type=policy_type,
                policy_number=number,
                insurer_name=insurer,
                check_status="unknown",
            )
            db.add(policy)
            db.flush()
            result = _view(policy)
        return JSONResponse(status_code=201, content=result, headers=_HEADERS)
    except IntegrityError:
        # The failed transaction has rolled back before this second lookup.
        try:
            with Session(request.app.state.engine) as db:
                patient_id = _owner(db, principal, "manage_policy")
                existing = find_policy(db, policy_type, number, insurer)
                if existing is not None and existing.patient_id == patient_id:
                    return JSONResponse(content=_view(existing), headers=_HEADERS)
        except SQLAlchemyError:
            raise AuthError(
                503, "policy_unavailable", "Полисы временно недоступны"
            ) from None
        raise AuthError(409, "policy_conflict", "Полис уже зарегистрирован") from None
    except SQLAlchemyError:
        raise AuthError(
            503, "policy_unavailable", "Полисы временно недоступны"
        ) from None
