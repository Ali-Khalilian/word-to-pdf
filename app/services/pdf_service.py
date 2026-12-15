import subprocess
import tempfile
from pathlib import Path
from app.utils.errors import AppError
from app.services.error_handler import error_handler

# Service Type Constants
SERVICE_TYPE_DOCUMENT = 0


def convert_docx_to_pdf(docx_bytes: bytes) -> bytes:
    """Convert DOCX to PDF using LibreOffice (Linux-compatible)."""
    max_retries = 2
    last_error = None
    
    for attempt in range(max_retries):
        try:
            with tempfile.TemporaryDirectory(prefix="psp-documents-") as temp_dir:
                temp_path = Path(temp_dir)
                source = temp_path / "document.docx"
                target = temp_path / "document.pdf"
                
                source.write_bytes(docx_bytes)
                
                # Run LibreOffice conversion
                result = subprocess.run(
                    [
                        "libreoffice",
                        "--headless",
                        "--convert-to", "pdf",
                        "--outdir", str(temp_path),
                        str(source)
                    ],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                
                if result.returncode != 0:
                    raise AppError(f"LibreOffice conversion failed: {result.stderr}", 500)
                
                if target.exists():
                    return target.read_bytes()
                else:
                    raise AppError("PDF file was not created", 500)
                    
        except subprocess.TimeoutExpired:
            error_handler.handle_error(
                Exception("LibreOffice conversion timeout"),
                status_code=500,
                context=f"convert_docx_to_pdf - attempt {attempt + 1}/{max_retries}",
                service_type=SERVICE_TYPE_DOCUMENT
            )
            last_error = Exception("Conversion timeout")
            if attempt < max_retries - 1:
                continue
            raise AppError("PDF conversion timeout", 500)
            
        except FileNotFoundError:
            raise AppError(
                "LibreOffice not installed. Install with: apt-get install libreoffice-writer",
                500
            )
        except AppError:
            raise
        except Exception as exc:
            error_handler.handle_error(
                exc,
                status_code=500,
                context=f"convert_docx_to_pdf - attempt {attempt + 1}/{max_retries}",
                service_type=SERVICE_TYPE_DOCUMENT
            )
            last_error = exc
            if attempt < max_retries - 1:
                continue
            raise AppError(f"PDF conversion failed: {exc}", 500) from exc
    
    raise AppError(f"PDF conversion failed after {max_retries} attempts: {last_error}", 500)
