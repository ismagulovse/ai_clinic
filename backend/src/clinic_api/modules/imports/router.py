"""Administrators upload laboratory files for validation and provenance."""

from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from clinic_api.modules.access.auth import AuthError, FullPrincipal, require_origin
from clinic_api.modules.access.authorization import (
    AccessDenied,
    ResourceRef,
    require_access,
)
from clinic_api.modules.imports.lab_files import (
    MAX_FILE_BYTES,
    LabFileError,
    save_lab_file,
)

router = APIRouter(prefix="/api/imports", tags=["imports"])


@router.post("/lab-files", status_code=201)
async def upload_lab_file(
    request: Request, principal: FullPrincipal, file: Annotated[UploadFile, File()]
) -> JSONResponse:
    require_origin(request)
    with Session(request.app.state.engine) as db:
        try:
            require_access(
                db, principal, "upload_lab_file", ResourceRef("import_collection", None)
            )
        except AccessDenied:
            raise AuthError(403, "forbidden", "Доступ запрещён") from None
    content = await file.read(MAX_FILE_BYTES + 1)
    try:
        with Session(request.app.state.engine) as db, db.begin():
            batch_id, valid, row_errors = save_lab_file(
                db,
                name=file.filename or "",
                content=content,
                uploaded_by=principal.user_id,
            )
    except LabFileError as exc:
        status = 413 if exc.code == "file_too_large" else 422
        raise AuthError(status, exc.code, exc.message) from None
    return JSONResponse(
        status_code=201,
        headers={"Cache-Control": "no-store"},
        content={
            "batch_id": batch_id,
            "valid_rows": valid,
            "error_rows": len(row_errors),
            "errors": row_errors,
        },
    )
