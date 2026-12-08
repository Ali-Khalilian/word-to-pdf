import json
from typing import Annotated
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response
from app.services.document_service import generate_docx, generate_multiple_docx
from app.utils.errors import AppError

router = APIRouter(prefix="/api/documents", tags=["Documents"])
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _parse_forms(raw: str | None) -> list[str]:
    if not raw:
        return []
    raw = raw.strip()
    if raw.startswith("["):
        try:
            values = json.loads(raw)
            if not isinstance(values, list):
                raise ValueError()
            return [str(value).strip() for value in values if str(value).strip()]
        except (json.JSONDecodeError, ValueError):
            raise AppError("Invalid forms array.", 400)
    return [value.strip() for value in raw.split(",") if value.strip()]


def _parse_data(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError("Invalid JSON in data field.", 400) from exc
    if not isinstance(value, dict):
        raise AppError("Data must be a JSON object.", 400)
    return value


async def _prepare(request: Request, files: list[UploadFile], psp: str | None, forms: str | None, data: str | None):
    if not files:
        raise AppError("No Word files uploaded. Please send template files.", 400)
    
    limit = request.app.state.max_upload_size_mb * 1024 * 1024
    templates = []
    for upload in files:
        filename = (upload.filename or "").lower()
        if not filename.endswith(".docx") and upload.content_type != DOCX_MIME:
            raise AppError("Only Word documents (.docx) are supported.", 400)
        content = await upload.read()
        if len(content) > limit:
            raise AppError(f"Each uploaded file must be smaller than {request.app.state.max_upload_size_mb} MB.", 413)
        templates.append(content)
    
    parsed_forms = _parse_forms(forms)
    # If no forms provided, generate default names based on file count
    if not parsed_forms:
        parsed_forms = [f"document_{i+1}" for i in range(len(templates))]
    
    return templates, parsed_forms, _parse_data(data)


def _response(content: bytes, filename: str, media_type: str, disposition: str) -> Response:
    filename = filename.replace('"', "")
    return Response(content, media_type=media_type, headers={
        "Content-Disposition": f'{disposition}; filename="{filename}"',
        "Cache-Control": "no-store",
        "Content-Length": str(len(content)),
    })


@router.post("/generate")
async def generate_documents(
    request: Request,
    files: Annotated[list[UploadFile], File()],
    data: Annotated[str | None, Form()] = None,
):
    templates, form_names, values = await _prepare(request, files, None, None, data)
    # Always convert to PDF
    convertToPdf = True
    if len(form_names) == 1 and len(templates) == 1:
        content, filename = generate_docx(templates[0], form_names, values, convertToPdf)
        return _response(content, filename, "application/pdf", "attachment")
    content, filename = generate_multiple_docx(templates, form_names, values, convertToPdf)
    return _response(content, filename, "application/zip", "attachment")


@router.post("/display")
async def generate_and_display(
    request: Request,
    files: Annotated[list[UploadFile], File()],
    data: Annotated[str | None, Form()] = None,
):
    templates, form_names, values = await _prepare(request, files, None, None, data)
    # Always convert to PDF
    convertToPdf = True
    if len(form_names) == 1 and len(templates) == 1:
        content, filename = generate_docx(templates[0], form_names, values, convertToPdf)
        return _response(content, filename, "application/pdf", "inline")
    content, filename = generate_multiple_docx(templates, form_names, values, convertToPdf)
    return _response(content, filename, "application/zip", "inline")
