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


async def registration_validation_error_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    if request.url.path == "/api/access/register":
        return invalid_registration_response()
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
