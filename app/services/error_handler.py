"""
Error Handling Service
Centralized error logging and handling for the application
"""
import os
import traceback
import httpx
from typing import Optional
from datetime import datetime
from dotenv import load_dotenv

# بارگذاری متغیرهای محیطی
load_dotenv()


class ErrorHandler:
    """Centralized error handler for logging and processing errors"""
    
    # Service Types
    SERVICE_TYPE_DOCUMENT = 0  # سرویس مدارک
    SERVICE_TYPE_STAMP = 1     # سرویس مهر
    
    def __init__(self):
        self.base_url = os.getenv("CRM_BASE_URL", "").rstrip("/")
        self.username = os.getenv("CRM_USERNAME", "")
        self.password = os.getenv("CRM_PASSWORD", "")
        self.token: Optional[str] = None
    
    async def _get_token(self) -> Optional[str]:
        """دریافت token از CRM برای احراز هویت"""
        if self.token:
            return self.token
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/system-user-auth",
                    json={"username": self.username, "password": self.password, "remember": False},
                    headers={"Content-Type": "application/json", "Accept": "application/json"}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    token_data = data.get("data", {})
                    self.token = token_data.get("token") if isinstance(token_data, dict) else None
                    return self.token
                    
        except Exception:
            # خطا در احراز هویت - بی‌صدا skip می‌کنیم
            return None
    
    async def _send_to_crm(
        self,
        error_code: int,
        service_type: int,
        description: str
    ) -> bool:
        """ارسال خطا به CRM"""
        
        # بررسی تنظیمات CRM
        if not self.base_url or not self.username or not self.password:
            # اگر CRM تنظیم نشده، skip کن
            return False
        
        try:
            token = await self._get_token()
            if not token:
                return False
            
            payload = {
                "errorCode": error_code,
                "serviceType": service_type,
                "description": description
            }
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/v2/hdoc/services-error-handling",
                    json=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "token": token,
                        "X-Requested-With": "XMLHttpRequest"
                    }
                )
                
                if response.status_code in [200, 201]:
                    print(f"  ✓ Error sent to CRM successfully")
                    return True
                else:
                    return False
                    
        except Exception:
            # خطا در ارسال به CRM - بی‌صدا skip می‌کنیم
            return False
    
    def handle_error(
        self,
        error: Exception,
        status_code: Optional[int] = None,
        context: Optional[str] = None,
        service_type: Optional[int] = None
    ) -> None:
        """
        Handle and log error information
        
        Args:
            error: The exception that occurred
            status_code: HTTP status code if applicable
            context: Additional context about where the error occurred
            service_type: 0 for Document service, 1 for Stamp service
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        print("=" * 80)
        print(f"[ERROR] {timestamp}")
        print("=" * 80)
        
        if service_type is not None:
            service_name = "Document Service" if service_type == 0 else "Stamp Service"
            print(f"Service Type: {service_type} ({service_name})")
        
        if context:
            print(f"Context: {context}")
        
        if status_code:
            print(f"Status Code: {status_code}")
        
        print(f"Error Type: {type(error).__name__}")
        print(f"Error Message: {str(error)}")
        
        print("\nFull Traceback:")
        print(traceback.format_exc())
        
        print("=" * 80)
        
        # ارسال به CRM (async)
        if service_type is not None and status_code is not None:
            # ساخت description کامل
            description = f"[{type(error).__name__}] {str(error)}"
            if context:
                description = f"{context} - {description}"
            
            # اجرای async در background
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # اگر loop در حال اجراست، task بساز
                    task = asyncio.create_task(self._send_to_crm(status_code, service_type, description))
                else:
                    # اگر loop نیست، sync اجرا کن
                    asyncio.run(self._send_to_crm(status_code, service_type, description))
            except RuntimeError:
                # اگر event loop وجود نداشت، یک loop جدید بساز
                asyncio.run(self._send_to_crm(status_code, service_type, description))
            except Exception as e:
                print(f"  ⚠ Could not schedule CRM error reporting: {e}")


# Global instance for easy import
error_handler = ErrorHandler()

