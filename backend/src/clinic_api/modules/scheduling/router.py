"""Read-only service catalog and future scheduling operations."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from clinic_api.modules.scheduling.models import Service
from clinic_api.modules.scheduling.policy_router import router as policy_router

router = APIRouter(prefix="/api/scheduling", tags=["scheduling"])
router.include_router(policy_router)


@router.get("/services")
def list_services(request: Request) -> JSONResponse:
    try:
        with request.app.state.engine.connect() as connection:
            rows = (
                connection.execute(
                    select(
                        Service.code,
                        Service.name,
                        Service.kind,
                        Service.default_analyte_code,
                    )
                    .where(Service.archived_at.is_(None))
                    .order_by(Service.code)
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "service_catalog_unavailable",
                    "message": "Справочник услуг временно недоступен",
                }
            },
        )
    return JSONResponse(content=[dict(row) for row in rows])
