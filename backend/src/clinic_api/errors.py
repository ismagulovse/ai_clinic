"""Safe public response for unexpected server errors."""

from fastapi import Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def invalid_registration_response() -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "invalid_registration",
                "message": "Проверьте данные формы",
            }
        },
    )


def invalid_auth_request_response() -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "invalid_auth_request",
                "message": "Проверьте данные формы",
            }
        },
        headers={"Cache-Control": "no-store"},
    )


async def registration_validation_error_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    if request.url.path == "/api/access/register":
        return invalid_registration_response()
    if request.url.path in {"/api/access/login", "/api/access/change-initial-password"}:
        return invalid_auth_request_response()
    if request.url.path == "/api/access/consents":
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "invalid_consents_request",
                    "message": "Проверьте данные согласий",
                }
            },
            headers={"Cache-Control": "no-store"},
        )
    if request.url.path == "/api/access/staff":
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "invalid_staff",
                    "message": "Проверьте данные сотрудника",
                }
            },
            headers={"Cache-Control": "no-store"},
        )
    if request.url.path.startswith("/api/access/staff/"):
        field = next(
            (
                part
                for issue in error.errors()
                for part in issue["loc"]
                if part
                in {"specialty", "full_name", "position", "service_codes", "role"}
            ),
            "specialty"
            if any(
                "specialty required" in str(issue.get("msg", ""))
                for issue in error.errors()
            )
            else "staff",
        )
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": f"invalid_{field}",
                    "message": f"Проверьте поле {field}",
                }
            },
            headers={"Cache-Control": "no-store"},
        )
    if request.url.path == "/api/scheduling/policies":
        fields = {
            "policy_type": "invalid_policy_type",
            "policy_number": "invalid_policy_number",
            "insurer_name": "invalid_insurer_name",
        }
        field = next(
            (
                part
                for issue in error.errors()
                for part in issue["loc"]
                if part in fields
            ),
            "policy_type",
        )
        return JSONResponse(
            status_code=400,
            content={
                "error": {"code": fields[field], "message": "Проверьте поля полиса"}
            },
            headers={"Cache-Control": "no-store"},
        )
    return await request_validation_exception_handler(request, error)


async def internal_error_handler(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_error",
                "message": "Внутренняя ошибка сервера",
            }
        },
    )
