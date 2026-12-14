from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from app.services.stamp_service import StampService
from app.services.error_handler import error_handler
import io
import zipfile

# Service Type Constants
SERVICE_TYPE_STAMP = 1

router = APIRouter()
stamp_service = StampService()

@router.post("/add")
async def add_stamps_to_documents(
    documents: list[UploadFile] = File(..., description="فایل‌های سند (PDF, JPG, PNG)"),
    stamps: list[UploadFile] = File(..., description="تصاویر مهر"),
    min_size: int = Form(200, description="حداقل اندازه مهر (پیکسل)"),
    max_size: int = Form(500, description="حداکثر اندازه مهر (پیکسل)"),
    margin: int = Form(20, description="فاصله از لبه‌ها (پیکسل)")
):
    """
    افزودن مهرها به مدارک
    
    همه مهرها روی همه مدارک اعمال می‌شوند:
    - 1 مهر → روی همه مدارک
    - 2 مهر → هر دو روی همه مدارک
    - و الی آخر...
    """
    try:
        # خواندن همه مهرها
        stamps_data = []
        for stamp in stamps:
            content = await stamp.read()
            stamps_data.append(content)
        
        # پردازش هر مدرک
        processed_documents = []
        
        for doc in documents:
            doc_content = await doc.read()
            
            # بررسی filename
            if not doc.filename:
                raise HTTPException(
                    status_code=400,
                    detail="نام فایل یافت نشد. مطمئن شوید فایل را به درستی انتخاب کرده‌اید."
                )
            
            # استخراج پسوند فایل
            if '.' in doc.filename:
                file_ext = '.' + doc.filename.split('.')[-1].lower()
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"فایل {doc.filename} فاقد پسوند است."
                )
            
            # اعتبارسنجی فرمت سند
            allowed_formats = ['.pdf', '.jpg', '.jpeg', '.png', '.bmp', '.tiff']
            if file_ext not in allowed_formats:
                raise HTTPException(
                    status_code=400,
                    detail=f"فرمت {doc.filename} ({file_ext}) پشتیبانی نمی‌شود. فرمت‌های مجاز: {', '.join(allowed_formats)}"
                )
            
            # اعمال همه مهرها روی این مدرک
            for idx, stamp_data in enumerate(stamps_data):
                # برای اولین مهر، موقعیت‌ها را ریست کن (سند جدید)
                reset = (idx == 0)
                
                doc_content = stamp_service.add_stamp_auto(
                    document_content=doc_content,
                    stamp_content=stamp_data,
                    file_extension=file_ext,
                    min_stamp_size=min_size,
                    max_stamp_size=max_size,
                    margin=margin,
                    reset_positions=reset  # فقط برای اولین مهر، موقعیت‌ها پاک می‌شود
                )
            
            processed_documents.append({
                'content': doc_content,
                'filename': doc.filename,
                'extension': file_ext
            })
        
        # اگر فقط یک مدرک بود، مستقیم برگردان
        if len(processed_documents) == 1:
            doc = processed_documents[0]
            if doc['extension'] == '.pdf':
                media_type = "application/pdf"
            else:
                media_type = "image/png"
            
            return StreamingResponse(
                io.BytesIO(doc['content']),
                media_type=media_type,
                headers={
                    "Content-Disposition": f"attachment; filename=stamped_{doc['filename']}"
                }
            )
        
        # برای چند مدرک، ZIP بساز
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for doc in processed_documents:
                filename = doc['filename'].rsplit('.', 1)[0]
                if doc['extension'] == '.pdf':
                    output_name = f"stamped_{filename}.pdf"
                else:
                    output_name = f"stamped_{filename}.png"
                
                zip_file.writestr(output_name, doc['content'])
        
        zip_buffer.seek(0)
        
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={
                "Content-Disposition": "attachment; filename=stamped_documents.zip"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        error_handler.handle_error(e, status_code=500, context="add_stamps_to_documents", service_type=SERVICE_TYPE_STAMP)
        raise HTTPException(status_code=500, detail=f"خطا در پردازش: {str(e)}")
