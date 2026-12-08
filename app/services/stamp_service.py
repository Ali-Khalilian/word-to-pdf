import io
import fitz  # PyMuPDF
import cv2
import numpy as np
from PIL import Image
from typing import Tuple, List, Optional

class StampService:
    """
    سرویس هوشمند افزودن مهر به اسناد
    با تشخیص خودکار بهترین موقعیت
    """
    
    def __init__(self):
        # اولویت‌های موقعیت مهر (به ترتیب اولویت)
        self.preferred_positions = [
            'bottom_right',  # پایین راست
            'bottom_left',   # پایین چپ
            'top_right',     # بالا راست
            'top_left'       # بالا چپ
        ]
    
    def add_stamp_auto(
        self,
        document_content: bytes,
        stamp_content: bytes,
        file_extension: str,
        min_stamp_size: int = 80,
        max_stamp_size: int = 200,
        margin: int = 20
    ) -> bytes:
        """
        افزودن خودکار مهر به سند (PDF یا تصویر)
        
        Args:
            document_content: محتوای فایل سند
            stamp_content: محتوای تصویر مهر
            file_extension: پسوند فایل (pdf, jpg, png, ...)
            min_stamp_size: حداقل اندازه مهر
            max_stamp_size: حداکثر اندازه مهر
            margin: فاصله از لبه‌ها
            
        Returns:
            محتوای فایل با مهر اضافه شده
        """
        try:
            file_ext = file_extension.lower().replace('.', '')
            
            if file_ext == 'pdf':
                return self._process_pdf(
                    document_content, stamp_content,
                    min_stamp_size, max_stamp_size, margin
                )
            elif file_ext in ['jpg', 'jpeg', 'png', 'bmp', 'tiff']:
                return self._process_image(
                    document_content, stamp_content,
                    min_stamp_size, max_stamp_size, margin
                )
            else:
                raise ValueError(f"فرمت فایل {file_ext} پشتیبانی نمی‌شود")
                
        except Exception as e:
            raise Exception(f"خطا در افزودن مهر: {str(e)}")
    
    def _process_pdf(
        self,
        pdf_content: bytes,
        stamp_content: bytes,
        min_size: int,
        max_size: int,
        margin: int
    ) -> bytes:
        """پردازش فایل PDF با کیفیت بالا - همه صفحات"""
        # باز کردن PDF
        doc = fitz.open(stream=pdf_content, filetype="pdf")
        
        # پردازش همه صفحات
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # ابعاد صفحه PDF
            page_rect = page.rect
            page_width = page_rect.width
            page_height = page_rect.height
            
            # تبدیل صفحه به تصویر با DPI بالاتر برای تحلیل بهتر
            pix = page.get_pixmap(dpi=300)
            img_data = pix.tobytes("png")
            
            # تحلیل تصویر و پیدا کردن بهترین موقعیت
            position, stamp_size = self._find_best_position(
                img_data, stamp_content, 
                pix.width, pix.height,
                min_size, max_size, margin
            )
            
            if position is None:
                # اگه فضا پیدا نشد، گوشه پایین راست بزار
                scale = page_width / pix.width
                position = (pix.width - stamp_size - margin, pix.height - stamp_size - margin)
            
            # تبدیل موقعیت از پیکسل به نقطه PDF
            scale = page_width / pix.width
            
            x_pdf = position[0] * scale
            y_pdf = position[1] * scale
            stamp_size_pdf = stamp_size * scale
            
            # آماده‌سازی تصویر مهر با کیفیت بالا
            stamp_img = Image.open(io.BytesIO(stamp_content))
            
            # اندازه واقعی مهر براساس PDF points
            actual_stamp_size = int(stamp_size_pdf)
            stamp_img_prepared = self._prepare_stamp_high_quality(stamp_img, actual_stamp_size * 4)  # 4x برای کیفیت بالا
            
            # ذخیره مهر به BytesIO با کیفیت بالا
            stamp_bytes = io.BytesIO()
            stamp_img_prepared.save(stamp_bytes, format='PNG', optimize=False, compress_level=0)
            stamp_bytes.seek(0)
            
            # مختصات PDF (از بالا-چپ)
            pdf_rect = fitz.Rect(
                x_pdf, 
                y_pdf, 
                x_pdf + stamp_size_pdf, 
                y_pdf + stamp_size_pdf
            )
            
            # افزودن مهر به PDF
            page.insert_image(
                pdf_rect, 
                stream=stamp_bytes.read(),
                keep_proportion=True,
                overlay=True
            )
        
        # ذخیره PDF با تنظیمات کیفیت بالا
        output = io.BytesIO()
        doc.save(
            output,
            garbage=4,
            deflate=True,
            clean=True
        )
        doc.close()
        output.seek(0)
        
        return output.read()
    
    def _process_image(
        self,
        img_content: bytes,
        stamp_content: bytes,
        min_size: int,
        max_size: int,
        margin: int
    ) -> bytes:
        """پردازش فایل تصویری با کیفیت بالا"""
        # خواندن تصویر اصلی
        img_array = np.frombuffer(img_content, np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        height, width = img.shape[:2]
        
        # پیدا کردن بهترین موقعیت
        position, stamp_size = self._find_best_position(
            img_content, stamp_content,
            width, height,
            min_size, max_size, margin
        )
        
        if position is None:
            raise Exception("فضای مناسبی برای مهر پیدا نشد")
        
        # آماده‌سازی مهر با کیفیت بالا
        stamp_img = Image.open(io.BytesIO(stamp_content))
        stamp_img = self._prepare_stamp_high_quality(stamp_img, stamp_size)
        
        # تبدیل به numpy array با کانال آلفا
        stamp_array = np.array(stamp_img)
        
        # اگر مهر کانال آلفا داره (شفافیت)
        if stamp_array.shape[2] == 4:
            stamp_rgb = stamp_array[:, :, :3]
            stamp_alpha = stamp_array[:, :, 3] / 255.0
            
            x, y = position
            # اعمال مهر با شفافیت و کیفیت بالا
            for c in range(3):
                img[y:y+stamp_size, x:x+stamp_size, c] = \
                    (stamp_alpha * stamp_rgb[:, :, c] + \
                    (1 - stamp_alpha) * img[y:y+stamp_size, x:x+stamp_size, c]).astype(np.uint8)
        else:
            # اعمال مهر بدون شفافیت
            x, y = position
            img[y:y+stamp_size, x:x+stamp_size] = cv2.cvtColor(stamp_array, cv2.COLOR_RGB2BGR)
        
        # تبدیل به bytes با کیفیت بالا
        encode_param = [int(cv2.IMWRITE_PNG_COMPRESSION), 0]  # بدون فشرده‌سازی
        _, encoded = cv2.imencode('.png', img, encode_param)
        return encoded.tobytes()
    
    def _find_best_position(
        self,
        img_content: bytes,
        stamp_content: bytes,
        width: int,
        height: int,
        min_size: int,
        max_size: int,
        margin: int
    ) -> Tuple[Optional[Tuple[int, int]], int]:
        """
        پیدا کردن بهترین موقعیت برای مهر
        با تشخیص فضاهای خالی
        """
        # تبدیل به numpy array
        img_array = np.frombuffer(img_content, np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        
        # تبدیل به خاکستری
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # تشخیص لبه‌ها (نواحی پر محتوا)
        edges = cv2.Canny(gray, 50, 150)
        
        # Blur برای بهتر شدن تحلیل
        edges_blur = cv2.GaussianBlur(edges, (21, 21), 0)
        
        # محاسبه اندازه بهینه مهر (نسبت به سایز سند)
        stamp_size = self._calculate_optimal_stamp_size(
            width, height, min_size, max_size
        )
        
        # بررسی موقعیت‌های مختلف
        positions = self._get_candidate_positions(
            width, height, stamp_size, margin
        )
        
        best_position = None
        min_density = float('inf')
        
        for pos_name, (x, y) in positions.items():
            # بررسی ناحیه
            if y + stamp_size > height or x + stamp_size > width:
                continue
            
            region = edges_blur[y:y+stamp_size, x:x+stamp_size]
            density = np.sum(region) / (stamp_size * stamp_size)
            
            # انتخاب ناحیه با کمترین تراکم (خالی‌تر)
            if density < min_density:
                min_density = density
                best_position = (x, y)
        
        return best_position, stamp_size
    
    def _get_candidate_positions(
        self,
        width: int,
        height: int,
        stamp_size: int,
        margin: int
    ) -> dict:
        """
        موقعیت‌های کاندید برای قرار دادن مهر
        فقط پایین صفحه (اولویت با فضاهای خالی)
        """
        positions = {
            'bottom_right': (width - stamp_size - margin, height - stamp_size - margin),
            'bottom_center': (width // 2 - stamp_size // 2, height - stamp_size - margin),
            'bottom_left': (margin, height - stamp_size - margin),
        }
        return positions
    
    def _calculate_optimal_stamp_size(
        self,
        width: int,
        height: int,
        min_size: int,
        max_size: int
    ) -> int:
        """
        محاسبه اندازه بهینه مهر نسبت به سایز سند
        """
        # 25% از کوچکترین ضلع
        optimal = int(min(width, height) * 0.25)
        
        # محدود کردن به بازه min و max
        return max(min_size, min(optimal, max_size))
    
    def _prepare_stamp_high_quality(self, stamp_img: Image.Image, size: int) -> Image.Image:
        """
        آماده‌سازی تصویر مهر با کیفیت بالا
        """
        # تبدیل به RGBA برای شفافیت
        if stamp_img.mode != 'RGBA':
            stamp_img = stamp_img.convert('RGBA')
        
        # محاسبه نسبت
        ratio = min(size / stamp_img.width, size / stamp_img.height)
        new_width = int(stamp_img.width * ratio)
        new_height = int(stamp_img.height * ratio)
        
        # Resize با الگوریتم LANCZOS (بهترین کیفیت)
        stamp_img = stamp_img.resize(
            (new_width, new_height), 
            Image.Resampling.LANCZOS
        )
        
        # ایجاد تصویر مربع با پس‌زمینه شفاف
        square_img = Image.new('RGBA', (size, size), (255, 255, 255, 0))
        
        # قرار دادن مهر در مرکز
        offset = ((size - new_width) // 2, (size - new_height) // 2)
        square_img.paste(stamp_img, offset, stamp_img)
        
        return square_img
