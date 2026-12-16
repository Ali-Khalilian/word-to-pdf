import os
import tempfile
import threading
from pathlib import Path
from app.utils.errors import AppError
from app.services.error_handler import error_handler

# Service Type Constants
SERVICE_TYPE_DOCUMENT = 0

# Cache Word application instance (reuse across requests)
_word_app = None
_word_lock = threading.Lock()


def _get_word_app():
    """Get or create Word application instance (thread-safe)."""
    global _word_app
    with _word_lock:
        if _word_app is None:
            import comtypes.client
            _word_app = comtypes.client.CreateObject("Word.Application")
            _word_app.Visible = False
            _word_app.DisplayAlerts = 0
            _word_app.ScreenUpdating = False
        return _word_app


def _reset_word_app():
    """Reset Word application if it's in a bad state."""
    global _word_app
    with _word_lock:
        if _word_app is not None:
            try:
                _word_app.Quit()
            except:
                pass
            _word_app = None


def convert_docx_to_pdf(docx_bytes: bytes) -> bytes:
    """Convert DOCX to PDF using Microsoft Office COM."""
    max_retries = 2
    last_error = None
    
    for attempt in range(max_retries):
        try:
            with tempfile.TemporaryDirectory(prefix="psp-documents-") as temp_dir:
                temp_path = Path(temp_dir)
                source = temp_path / "document.docx"
                target = temp_path / "document.pdf"
                
                source.write_bytes(docx_bytes)
                
                word = _get_word_app()
                doc = None
                
                with _word_lock:
                    try:
                        doc = word.Documents.Open(str(source.absolute()))
                        doc.SaveAs(str(target.absolute()), FileFormat=17)
                        
                        if target.exists():
                            return target.read_bytes()
                        else:
                            raise AppError("PDF file was not created", 500)
                    finally:
                        if doc:
                            try:
                                doc.Close(SaveChanges=False)
                            except:
                                pass
                    
        except ImportError:
            raise AppError(
                "comtypes library not installed. Run: pip install comtypes",
                500
            )
        except AppError:
            raise
        except Exception as exc:
            error_handler.handle_error(exc, status_code=500, context=f"convert_docx_to_pdf - attempt {attempt + 1}/{max_retries}", service_type=SERVICE_TYPE_DOCUMENT)
            last_error = exc
            # On error, reset Word app and retry
            if attempt < max_retries - 1:
                _reset_word_app()
                continue
            # Last attempt failed
            raise AppError(f"PDF conversion failed: {exc}", 500) from exc
    
    # Should not reach here, but just in case
    raise AppError(f"PDF conversion failed after {max_retries} attempts: {last_error}", 500)
