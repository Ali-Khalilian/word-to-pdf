import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from app.api.document_routes import router as document_router
from app.api.stamp_routes import router as stamp_router
from app.api.scheduler_routes import router as scheduler_router
from app.services.scheduler import get_scheduler
from app.utils.errors import AppError
from app.services.error_handler import error_handler

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / "public"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """مدیریت lifecycle اپلیکیشن"""
    # Startup: راه‌اندازی scheduler
    scheduler = get_scheduler()
    scheduler.start()
    print("✓ Application started with background scheduler")
    
    yield
    
    # Shutdown: توقف scheduler
    scheduler.stop()
    print("✓ Application shutdown complete")


app = FastAPI(
    title="Document Services API", 
    version="2.0.0", 
    description="سرویس‌های مدیریت اسناد، مهر و همگام‌سازی خودکار با CRM",
    lifespan=lifespan
)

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
app.include_router(scheduler_router, prefix="/api/scheduler", tags=["Scheduler"])


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    error_handler.handle_error(exc, status_code=exc.status_code, context="AppError handler")
    body = {"success": False, "message": exc.message}
    if exc.details is not None:
        body["details"] = exc.details
    if os.getenv("ENVIRONMENT", "development") == "development":
        body["error"] = exc.message
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    error_handler.handle_error(exc, status_code=500, context="Unexpected error handler")
    body = {"success": False, "message": "Document generation failed."}
    if os.getenv("ENVIRONMENT", "development") == "development":
        body["error"] = str(exc)
    return JSONResponse(status_code=500, content=body)


@app.get("/health")
async def health():
    scheduler = get_scheduler()
    scheduler_status = scheduler.get_status()
    
    return {
        "success": True, 
        "service": "Document Services API",
        "version": "2.0.0",
        "modules": ["document-generation", "stamp-service", "crm-sync"],
        "scheduler": {
            "running": scheduler_status["scheduler"]["running"],
            "next_run": scheduler_status["scheduler"]["next_run"]
        }
    }


if PUBLIC_DIR.exists():
    app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")
