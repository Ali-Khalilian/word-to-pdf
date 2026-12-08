from datetime import datetime
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
from app.services.pdf_service import convert_docx_to_pdf
from app.services.template_service import render_docx
from app.utils.errors import AppError


def _validate(forms: list[str], data: dict) -> None:
    if not forms:
        raise AppError("Forms array is required.", 400)
    if not isinstance(data, dict):
        raise AppError("Data object is required.", 400)


def generate_docx(template: bytes, forms: list[str], data: dict, convert_to_pdf: bool):
    if not template:
        raise AppError("Template must be an uploaded Word file.", 400)
    _validate(forms, data)
    try:
        output = render_docx(template, data)
        extension = "docx"
        if convert_to_pdf:
            output = convert_docx_to_pdf(output)
            extension = "pdf"
        return output, f"{forms[0]}.{extension}"
    except AppError:
        raise
    except Exception as exc:
        raise AppError(f"Could not process form: {exc}", 500) from exc


def generate_multiple_docx(templates: list[bytes], forms: list[str], data: dict, convert_to_pdf: bool):
    if not templates:
        raise AppError("Templates must be a non-empty array of Word files.", 400)
    _validate(forms, data)
    output = BytesIO()
    try:
        with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
            for index, template in enumerate(templates):
                form_name = forms[index] if index < len(forms) else f"form_{index}"
                content = render_docx(template, data)
                extension = "docx"
                if convert_to_pdf:
                    content = convert_docx_to_pdf(content)
                    extension = "pdf"
                filename = f"{form_name}.{extension}"
                if len(templates) > 1 or len(forms) > 1:
                    filename = f"{form_name}_{index + 1}.{extension}"
                archive.writestr(filename, content)
        stamp = int(datetime.now().timestamp() * 1000)
        return output.getvalue(), f"documents-{stamp}.zip"
    except AppError:
        raise
    except Exception as exc:
        raise AppError(f"Could not generate ZIP: {exc}", 500) from exc
