"""Safe public response for unexpected server errors."""

from fastapi import Request
from fastapi.responses import JSONResponse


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
