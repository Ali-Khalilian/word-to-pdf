from io import BytesIO
from docxtpl import DocxTemplate
from jinja2 import Environment, Undefined
from app.utils.errors import AppError
from app.services.error_handler import error_handler

# Service Type Constants
SERVICE_TYPE_DOCUMENT = 0


class SilentUndefined(Undefined):
    """Return empty string for undefined variables instead of raising error."""
    def _fail_with_undefined_error(self, *args, **kwargs):
        return ''
    
    __add__ = __radd__ = __mul__ = __rmul__ = __div__ = __rdiv__ = \
    __truediv__ = __rtruediv__ = __floordiv__ = __rfloordiv__ = \
    __mod__ = __rmod__ = __pos__ = __neg__ = __call__ = \
    __getitem__ = __lt__ = __le__ = __gt__ = __ge__ = __int__ = \
    __float__ = __complex__ = __pow__ = __rpow__ = \
    lambda self, *args, **kwargs: self._fail_with_undefined_error()
    
    def __str__(self):
        return ''
    
    def __len__(self):
        return 0
    
    def __bool__(self):
        return False


def render_docx(template_bytes: bytes, data: dict) -> bytes:
    """Fill a DOCX template using {{variableName}} placeholders."""
    try:
        template = DocxTemplate(BytesIO(template_bytes))
        # Use SilentUndefined to allow optional variables
        silent_env = Environment(undefined=SilentUndefined, autoescape=False)
        template.render(data, jinja_env=silent_env)
        output = BytesIO()
        template.save(output)
        return output.getvalue()
    except Exception as exc:
        error_handler.handle_error(exc, status_code=422, context="render_docx", service_type=SERVICE_TYPE_DOCUMENT)
        raise AppError(f"Could not populate Word template: {exc}", 422) from exc
