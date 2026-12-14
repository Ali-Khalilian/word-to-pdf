"""
Scheduler Management API
API برای مدیریت و مانیتورینگ scheduler
"""
from fastapi import APIRouter
from app.services.scheduler import get_scheduler
from app.services.error_handler import error_handler

router = APIRouter()


@router.get("/status")
async def get_scheduler_status():
    """
    دریافت وضعیت scheduler و آمار worker
    
    Returns:
        اطلاعات scheduler، زمان اجرای بعدی، و آمار پردازش مدارک
    """
    scheduler = get_scheduler()
    status = scheduler.get_status()
    
    return {
        "success": True,
        "data": status
    }


@router.post("/trigger")
async def trigger_manual_run():
    """
    اجرای دستی worker (بدون انتظار برای چرخه بعدی)
    برای تست یا اجرای فوری
    
    Returns:
        نتیجه پردازش
    """
    scheduler = get_scheduler()
    result = await scheduler.trigger_manual_run()
    
    return {
        "success": True,
        "data": result
    }


@router.post("/start")
async def start_scheduler():
    """
    راه‌اندازی scheduler (در صورتی که متوقف شده باشد)
    
    Returns:
        تایید راه‌اندازی
    """
    scheduler = get_scheduler()
    scheduler.start()
    
    return {
        "success": True,
        "message": "Scheduler started"
    }


@router.post("/stop")
async def stop_scheduler():
    """
    توقف scheduler
    
    Returns:
        تایید توقف
    """
    scheduler = get_scheduler()
    scheduler.stop()
    
    return {
        "success": True,
        "message": "Scheduler stopped"
    }



@router.get("/test-crm")
async def test_crm_connection():
    """
    تست اتصال به CRM و دریافت مدارک
    برای debug
    """
    from app.services.crm_client import CRMClient
    
    try:
        async with CRMClient() as crm:
            # تست احراز هویت
            await crm._ensure_authenticated()
            
            # تست دریافت مدارک
            documents = await crm.get_pending_documents()
            
            return {
                "success": True,
                "token_exists": crm.token is not None,
                "token_preview": crm.token[:30] + "..." if crm.token else None,
                "documents_count": len(documents),
                "documents": documents
            }
    except Exception as e:
        error_handler.handle_error(e, status_code=500, context="test_crm_connection")
        return {
            "success": False,
            "error": str(e)
        }
