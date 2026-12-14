from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

from app.services.crm_client import CRMClient
from app.services.stamp_service import StampService
from app.services.error_handler import error_handler

# Service Type Constants
SERVICE_TYPE_STAMP = 1

COMPANY_STAMP = "assets/stamp_مهر_شرکت.png"
IRANKISH_STAMP = "assets/stamp_مهر_ایرانکیش.jpg"


class DocumentWorker:
    def __init__(self):
        self.is_running = False
        self.stats = {
            "total_runs": 0,
            "total_documents_processed": 0,
            "total_documents_failed": 0,
            "last_run": None,
            "last_error": None,
        }

    def get_stats(self) -> Dict[str, Any]:
        return {**self.stats, "is_running": self.is_running}

    # ─── Main cycle ──────────────────────────────────────────────────────────

    async def process_pending_documents(self) -> Dict[str, Any]:
        """پردازش مدارک در انتظار مهر — هر ۱۰ دقیقه توسط scheduler فراخوانی می‌شود."""
        if self.is_running:
            return {"status": "skipped", "reason": "already_running"}

        self.is_running = True
        self.stats["total_runs"] += 1
        processed = failed = 0
        errors = []

        try:
            async with CRMClient() as crm:
                pending = await crm.get_pending_documents()
                if not pending:
                    return {"status": "success", "processed": 0, "failed": 0}

                # مهر زدن و گروه‌بندی بر اساس فرآیند
                processes: dict = defaultdict(list)
                for doc in pending:
                    try:
                        stamped = await self._stamp_document(crm, doc)
                        processes[stamped["process_id"]].append(stamped)
                        processed += 1
                    except Exception as e:
                        error_handler.handle_error(e, context=f"stamp_document - doc_id: {doc.get('id')}", service_type=SERVICE_TYPE_STAMP)
                        failed += 1
                        errors.append(f"{doc.get('id')}: {e}")
                        print(f"  ✗ {doc.get('id')}: {e}")

                # آپلود و ثبت به تفکیک هر فرآیند
                for process_id, docs in processes.items():
                    try:
                        await self._upload_process(crm, process_id, docs)
                    except Exception as e:
                        error_handler.handle_error(e, context=f"upload_process - process_id: {process_id}", service_type=SERVICE_TYPE_STAMP)
                        print(f"  ✗ Process {process_id} failed: {e}")

            self.stats["total_documents_processed"] += processed
            self.stats["total_documents_failed"] += failed
            self.stats["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if errors:
                self.stats["last_error"] = errors[0]

            print(f"✓ Cycle done — processed: {processed}, failed: {failed}")
            return {"status": "success", "processed": processed, "failed": failed, "errors": errors or None}

        except Exception as e:
            error_handler.handle_error(e, context="process_pending_documents - main cycle", service_type=SERVICE_TYPE_STAMP)
            self.stats["last_error"] = str(e)
            return {"status": "error", "message": str(e)}

        finally:
            self.is_running = False

    # ─── Helpers ─────────────────────────────────────────────────────────────

    async def _upload_process(self, crm: CRMClient, process_id: str, docs: list) -> None:
        """آپلود تمام فایل‌های یک فرآیند و ثبت نهایی."""
        uploaded = []
        for doc in docs:
            file_id = await crm.upload_file_to_formflex(
                file_content=doc["file_content"],
                filename=doc["filename"]
            )
            uploaded.append({
                "doc_record_id": doc["doc_record_id"],
                "stamped_file_id": file_id,
                "filename": doc["filename"]
            })

        await crm.submit_stamped_documents_for_process(
            process_id=process_id,
            documents=uploaded
        )

    async def _stamp_document(self, crm: CRMClient, doc: Dict[str, Any]) -> Dict[str, Any]:
        """دانلود، مهرزنی و بازگشت محتوای آماده برای آپلود."""
        doc_record_id = doc.get("id")
        file_id       = doc.get("file")
        document_name = doc.get("documentName", "")
        psp           = doc.get("psp", "")
        process_id    = doc.get("allocateDeviceProcessId")

        if not file_id:
            raise ValueError("file (UUID) missing in document")

        # دانلود
        downloaded    = await crm.download_document(file_id)
        content       = downloaded["content"]
        ext           = downloaded["extension"]

        # مهر شرکت (همیشه)
        stamp_svc = StampService()
        content = stamp_svc.add_stamp_auto(
            document_content=content,
            stamp_content=_read_stamp(COMPANY_STAMP),
            file_extension=ext,
            reset_positions=True
        )

        # مهر ایرانکیش (فقط PDF قرارداد با PSP=ایرانکیش)
        if _is_irankish(psp) and ext.lower() == "pdf" and "قرارداد" in document_name:
            content = stamp_svc.add_stamp_auto(
                document_content=content,
                stamp_content=_read_stamp(IRANKISH_STAMP),
                file_extension=ext,
                reset_positions=False
            )

        return {
            "doc_record_id": doc_record_id,
            "process_id":    process_id,
            "file_content":  content,
            "filename":      f"stamped_{document_name}_{file_id}.{ext}"
        }


# ─── Module-level helpers ─────────────────────────────────────────────────────

def _read_stamp(path: str) -> bytes:
    if not Path(path).exists():
        raise FileNotFoundError(f"Stamp file not found: {path}")
    return Path(path).read_bytes()


def _is_irankish(psp: str) -> bool:
    normalized = psp.replace(" ", "").replace("\u200c", "").lower()
    return "ایرانکیش" in normalized or "irankish" in normalized
