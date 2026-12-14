import os
import uuid
import json
import httpx
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from app.services.error_handler import error_handler


class CRMClient:
    def __init__(self):
        self.base_url = os.getenv("CRM_BASE_URL", "").rstrip("/")
        self.username = os.getenv("CRM_USERNAME", "")
        self.password = os.getenv("CRM_PASSWORD", "")
        self.token: Optional[str] = None
        self.token_expires_at: Optional[datetime] = None
        self.client = httpx.AsyncClient(timeout=30.0)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()

    # ─── Auth ────────────────────────────────────────────────────────────────

    async def _ensure_authenticated(self) -> None:
        if not self.token or datetime.now() >= self.token_expires_at:
            await self._authenticate()

    async def _authenticate(self) -> None:
        url = f"{self.base_url}/api/system-user-auth"
        try:
            response = await self.client.post(
                url,
                json={"username": self.username, "password": self.password, "remember": False},
                headers={"Content-Type": "application/json", "Accept": "application/json"}
            )
            response.raise_for_status()
            data = response.json()

            token_data = data.get("data", {})
            self.token = token_data.get("token") if isinstance(token_data, dict) else None
            if not self.token:
                raise ValueError("Token not found in authentication response")

            expires_in = data.get("expires_in", 86400)
            self.token_expires_at = datetime.now() + timedelta(seconds=expires_in - 600)
            print(f"✓ Authenticated. Token expires at: {self.token_expires_at}")

        except httpx.HTTPError as e:
            error_handler.handle_error(e, context="CRMClient._authenticate")
            raise RuntimeError(f"CRM authentication failed: {e}") from e

    # ─── API ─────────────────────────────────────────────────────────────────

    async def get_pending_documents(self) -> List[Dict[str, Any]]:
        """دریافت مدارکی که نیاز به مهر دارند."""
        await self._ensure_authenticated()

        response = await self.client.post(
            f"{self.base_url}/api/v2/hdoc/pending-stamps",
            json={},
            headers=self._headers()
        )
        response.raise_for_status()
        data = response.json()

        result_data = data.get("data") or {}
        documents = result_data.get("result") or result_data.get("actionResult") or []
        if not isinstance(documents, list):
            documents = []

        print(f"✓ {len(documents)} pending document(s) retrieved")
        return documents

    async def download_document(self, file_id: str) -> Dict[str, Any]:
        """دانلود فایل مدرک از formflex."""
        await self._ensure_authenticated()

        response = await self.client.get(
            f"{self.base_url}/api/sys/formflex-file-download",
            params={"id": file_id},
            headers=self._headers()
        )
        response.raise_for_status()

        content_type = response.headers.get("content-type", "")
        if "json" in content_type:
            raise ValueError(f"Download returned JSON instead of file: {response.text[:200]}")

        content = response.content
        extension = self._detect_extension(content, content_type)
        print(f"  ✓ Downloaded {len(content):,} bytes ({extension})")
        return {"content": content, "extension": extension}

    async def upload_file_to_formflex(
        self,
        file_content: bytes,
        filename: str,
        file_id: str = None
    ) -> str:
        """آپلود فایل مهرشده به formflex."""
        await self._ensure_authenticated()

        file_id = file_id or str(uuid.uuid4()).upper()
        mime = self._mime_type(filename)

        response = await self.client.post(
            f"{self.base_url}/api/sys/formflex-file-upload",
            params={"id": file_id},
            files={"file": (filename, file_content, mime)},
            data={
                "chunkIndex": "0",
                "chunkTotal": "1",
                "name": filename,
                "id": file_id,
                "size": str(len(file_content))
            },
            headers={"Accept": "application/json", "token": self.token, "X-Requested-With": "XMLHttpRequest"}
        )
        response.raise_for_status()
        print(f"  ✓ Uploaded {filename} → {file_id}")
        return file_id

    async def submit_stamped_documents_for_process(
        self,
        process_id: str,
        documents: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        ثبت مدارک مهرزده برای یک فرآیند.

        documents: [{"doc_record_id": str, "stamped_file_id": str, "filename": str}, ...]
        """
        await self._ensure_authenticated()

        payload = {
            "allocateDeviceProcessId": process_id,
            "stampedDocuments": [
                {"id": d["doc_record_id"], "fileId": d["stamped_file_id"], "name": d["filename"]}
                for d in documents
            ]
        }

        response = await self.client.post(
            f"{self.base_url}/api/v2/hdoc/upload-stamped",
            json=payload,
            headers=self._headers()
        )

        result = response.json() if "json" in response.headers.get("content-type", "") else {"raw": response.text}

        if response.status_code >= 400:
            raise RuntimeError(f"submit_stamped_documents failed [{response.status_code}]: {result}")

        print(f"  ✓ Submitted {len(documents)} document(s) for process {process_id}")
        return result

    # ─── Helpers ─────────────────────────────────────────────────────────────

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "token": self.token,
            "X-Requested-With": "XMLHttpRequest"
        }

    @staticmethod
    def _mime_type(filename: str) -> str:
        if filename.endswith(".png"):
            return "image/png"
        if filename.endswith((".jpg", ".jpeg")):
            return "image/jpeg"
        return "application/pdf"

    @staticmethod
    def _detect_extension(content: bytes, content_type: str) -> str:
        if content[:8] == b'\x89PNG\r\n\x1a\n' or "png" in content_type:
            return "png"
        if content[:3] == b'\xff\xd8\xff' or "jpeg" in content_type:
            return "jpg"
        return "pdf"
