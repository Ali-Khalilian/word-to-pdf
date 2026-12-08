# PSP Document Service — Python

Python migration of the original Node.js document service. The HTTP API, DOCX template rendering, optional PDF conversion, and ZIP creation are now implemented in Python.

## Technology

- FastAPI + Uvicorn — HTTP server and API
- python-multipart — multipart uploads
- docxtpl + Jinja2 — Word template rendering using `{{variableName}}`
- Python `zipfile` — ZIP archive creation
- LibreOffice — DOCX-to-PDF conversion

The existing `public/` browser interface is retained as HTML/CSS/JavaScript. A browser-based web interface inherently uses HTML/CSS/JavaScript; all server-side logic and document processing are Python.

## Requirements

- Python 3.10+
- LibreOffice only if PDF conversion is required

## Windows installation

1. Install Python.
2. Install LibreOffice if you need PDF output: https://www.libreoffice.org/download/download-libreoffice/
3. Open this folder in PowerShell and create a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

4. If LibreOffice is not on PATH, set `LIBREOFFICE_PATH` in `.env`, for example:

```env
LIBREOFFICE_PATH=C:\Program Files\LibreOffice\program\soffice.exe
```

5. Run:

```powershell
python main.py
```

Open http://localhost:3000. Interactive API documentation: http://localhost:3000/docs.

## API

### `GET /health`

Returns service health.

### `POST /api/documents/generate`

Accepts `multipart/form-data`:

| Field | Type | Required | Description |
|---|---|---:|---|
| `psp` | string | Yes | PSP key, e.g. `saman` |
| `forms` | string | Yes | Comma-separated form names or a JSON array string |
| `files` | file, repeated | Yes | One or more `.docx` templates |
| `data` | string | No | JSON object for Word placeholders |
| `convertToPdf` | boolean | No | `true` to convert output to PDF |

One template and one form returns one DOCX/PDF file. Multiple templates or forms return a ZIP archive.

### `POST /api/documents/display`

Same inputs as `/generate`, but returns `Content-Disposition: inline`.

## PowerShell request example

```powershell
curl.exe -X POST http://localhost:3000/api/documents/generate `
  -F "psp=saman" `
  -F "forms=contract" `
  -F 'data={"customerName":"Ali","nationalCode":"1234567890","phone":"09123456789","address":"Isfahan"}' `
  -F "files=@templates\contract.docx"
```

Replace the template path with your actual `.docx` file. Repeat the `files` field to upload multiple templates.

## Word template variables

Add placeholders to your Word file:

```text
{{customerName}}
{{nationalCode}}
{{phone}}
{{address}}
```

Send matching keys in the `data` JSON object. Undefined template variables raise a rendering error instead of being silently replaced with blank text.

## Configuration

See `.env.example` for host, port, CORS, upload size, LibreOffice executable path, and PDF conversion timeout.

## Migration notes

- PSP keys (`saman`, `parsian`, `sadad`, `pardakhtnovin`) are retained in `app/config/providers.py`.
- The original ZIP did not contain actual DOCX templates; none have been invented.
- `.doc` binary files are not supported by the template engine; convert them to `.docx` first.
