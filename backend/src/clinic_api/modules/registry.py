"""Explicit attachment points for the six domain modules."""

from fastapi import FastAPI

from clinic_api.modules.access.router import router as access_router
from clinic_api.modules.imports.router import router as imports_router
from clinic_api.modules.medical_records.router import router as medical_records_router
from clinic_api.modules.notifications.router import router as notifications_router
from clinic_api.modules.reporting.router import router as reporting_router
from clinic_api.modules.scheduling.router import router as scheduling_router

MODULE_ROUTERS = {
    "access": access_router,
    "scheduling": scheduling_router,
    "medical_records": medical_records_router,
    "imports": imports_router,
    "notifications": notifications_router,
    "reporting": reporting_router,
}


def register_modules(app: FastAPI) -> None:
    for router in MODULE_ROUTERS.values():
        app.include_router(router)
