"""Current API and database availability contract."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from clinic_api.database import database_is_available

router = APIRouter()


@router.get("/api/health")
def health(request: Request) -> JSONResponse:
    available = database_is_available(request.app.state.engine)
    return JSONResponse(
        status_code=200 if available else 503,
        content={"api": "ok", "database": "ok" if available else "unavailable"},
    )
