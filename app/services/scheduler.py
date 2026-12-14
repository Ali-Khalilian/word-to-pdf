"""
Background Scheduler
زمان‌بند پس‌زمینه برای اجرای خودکار پردازش مدارک
"""
import os
import asyncio
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from app.services.document_worker import DocumentWorker
from app.services.error_handler import error_handler


class DocumentScheduler:
    def __init__(self):
        self.scheduler: Optional[AsyncIOScheduler] = None
        self.worker = DocumentWorker()
        self.interval_minutes = int(os.getenv("CRM_SYNC_INTERVAL_MINUTES", "10"))

    def start(self):
        """راه‌اندازی scheduler"""
        if self.scheduler is not None:
            print("⚠ Scheduler already running")
            return

        self.scheduler = AsyncIOScheduler()
        
        # افزودن job برای اجرای هر N دقیقه
        self.scheduler.add_job(
            self._run_worker,
            trigger=IntervalTrigger(minutes=self.interval_minutes),
            id="document_processor",
            name="Process Pending Documents",
            replace_existing=True,
            max_instances=1  # فقط یک instance همزمان
        )
        
        self.scheduler.start()
        print(f"✓ Scheduler started - Running every {self.interval_minutes} minutes")
        
        # اجرای اولیه (اختیاری - بلافاصله بعد از start)
        # asyncio.create_task(self._run_worker())

    def stop(self):
        """توقف scheduler"""
        if self.scheduler:
            self.scheduler.shutdown(wait=False)
            self.scheduler = None
            print("✓ Scheduler stopped")

    async def _run_worker(self):
        """اجرای worker - این متد توسط scheduler صدا زده می‌شود"""
        try:
            await self.worker.process_pending_documents()
        except Exception as e:
            error_handler.handle_error(e, context="scheduler._run_worker", service_type=1)  # مهر
            print(f"✗ Scheduler job failed: {e}")

    def get_status(self) -> dict:
        """وضعیت scheduler و worker"""
        return {
            "scheduler": {
                "running": self.scheduler is not None,
                "interval_minutes": self.interval_minutes,
                "next_run": self._get_next_run_time()
            },
            "worker": self.worker.get_stats()
        }

    def _get_next_run_time(self) -> Optional[str]:
        """زمان اجرای بعدی"""
        if not self.scheduler:
            return None
        
        job = self.scheduler.get_job("document_processor")
        if job and job.next_run_time:
            return job.next_run_time.strftime("%Y-%m-%d %H:%M:%S")
        
        return None

    async def trigger_manual_run(self) -> dict:
        """
        اجرای دستی worker (بدون انتظار برای scheduler)
        برای تست یا اجرای فوری
        """
        print("🔧 Manual trigger requested")
        result = await self.worker.process_pending_documents()
        return result


# Instance سراسری
_scheduler_instance: Optional[DocumentScheduler] = None


def get_scheduler() -> DocumentScheduler:
    """دریافت instance سراسری scheduler"""
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = DocumentScheduler()
    return _scheduler_instance
