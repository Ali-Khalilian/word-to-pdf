import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from app.api.document_routes import router as document_router
from app.api.stamp_routes import router as stamp_router
from app.utils.errors import AppError

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / "public"
app = FastAPI(title="Document Services API", version="1.0.0", description="سرویس‌های مدیریت اسناد و مهر")

raw_origins = os.getenv("CORS_ORIGIN", "*").strip()
origins = ["*"] if raw_origins == "*" else [item.strip() for item in raw_origins.split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.state.max_upload_size_mb = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))

# Include routers
app.include_router(document_router, prefix="/api/document", tags=["Documents"])
app.include_router(stamp_router, prefix="/api/stamp", tags=["Stamp"])


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    body = {"success": False, "message": exc.message}
    if exc.details is not None:
        body["details"] = exc.details
    if os.getenv("ENVIRONMENT", "development") == "development":
        body["error"] = exc.message
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    body = {"success": False, "message": "Document generation failed."}
    if os.getenv("ENVIRONMENT", "development") == "development":
        body["error"] = str(exc)
    return JSONResponse(status_code=500, content=body)


@app.get("/health")
async def health():
    return {
        "success": True, 
        "service": "Document Services API",
        "modules": ["document-generation", "stamp-service"]
    }


if PUBLIC_DIR.exists():
    app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")
