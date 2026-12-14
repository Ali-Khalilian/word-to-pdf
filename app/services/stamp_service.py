import io
import fitz
import cv2
import numpy as np
from PIL import Image, ImageEnhance
from typing import Tuple, List, Optional, Dict
from app.services.error_handler import error_handler

# Service Type Constants
SERVICE_TYPE_STAMP = 1


class StampService:
    """افزودن هوشمند مهر به اسناد با تشخیص خودکار بهترین موقعیت."""

    def __init__(self):
        # موقعیت‌های استفاده‌شده برای جلوگیری از تداخل مهرها {page_id: [(x, y, size), ...]}
        self._used: Dict[str, List[Tuple[int, int, int]]] = {}

    def add_stamp_auto(
        self,
        document_content: bytes,
        stamp_content: bytes,
        file_extension: str,
        min_stamp_size: int = 80,
        max_stamp_size: int = 200,
        margin: int = 20,
        reset_positions: bool = False
    ) -> bytes:
        """افزودن مهر به سند PDF یا تصویر."""
        if reset_positions:
            self._used.clear()

        try:
            ext = file_extension.lower().lstrip(".")
            if ext == "pdf":
                return self._stamp_pdf(document_content, stamp_content, min_stamp_size, max_stamp_size, margin)
            if ext in {"jpg", "jpeg", "png", "bmp", "tiff"}:
                return self._stamp_image(document_content, stamp_content, min_stamp_size, max_stamp_size, margin)
            raise ValueError(f"فرمت {ext} پشتیبانی نمی‌شود")
        except Exception as e:
            error_handler.handle_error(e, context=f"add_stamp_auto - file_extension: {file_extension}", service_type=SERVICE_TYPE_STAMP)
            raise

    # ─── PDF ─────────────────────────────────────────────────────────────────

    def _stamp_pdf(self, pdf: bytes, stamp: bytes, min_sz: int, max_sz: int, margin: int) -> bytes:
        doc = fitz.open(stream=pdf, filetype="pdf")

        for i, page in enumerate(doc):
            pw, ph = page.rect.width, page.rect.height
            pix = page.get_pixmap(dpi=300)
            img_bytes = pix.tobytes("png")

            pos, size = self._best_position(img_bytes, pix.width, pix.height, min_sz, max_sz, margin, f"page_{i}")
            if pos is None:
                pos = (pix.width - size - margin, pix.height - size - margin)

            scale = pw / pix.width
            x, y = pos[0] * scale, pos[1] * scale
            sz = size * scale

            stamp_img = self._prepare_stamp(Image.open(io.BytesIO(stamp)), int(sz) * 6)
            buf = io.BytesIO()
            stamp_img.save(buf, format="PNG", compress_level=0)
            buf.seek(0)

            page.insert_image(fitz.Rect(x, y, x + sz, y + sz), stream=buf.read(), overlay=True)

        out = io.BytesIO()
        doc.save(out, garbage=4, deflate=True, clean=True)
        doc.close()
        return out.getvalue()

    # ─── Image ───────────────────────────────────────────────────────────────

    def _stamp_image(self, img_bytes: bytes, stamp: bytes, min_sz: int, max_sz: int, margin: int) -> bytes:
        img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        h, w = img.shape[:2]

        pos, size = self._best_position(img_bytes, w, h, min_sz, max_sz, margin, "image_0")
        if pos is None:
            raise ValueError("فضای مناسبی برای مهر پیدا نشد")

        stamp_img = self._prepare_stamp(Image.open(io.BytesIO(stamp)), size)
        sa = np.array(stamp_img)
        x, y = pos

        if sa.shape[2] == 4:
            rgb, alpha = sa[:, :, :3], sa[:, :, 3] / 255.0
            for c in range(3):
                img[y:y+size, x:x+size, c] = (
                    alpha * rgb[:, :, c] + (1 - alpha) * img[y:y+size, x:x+size, c]
                ).astype(np.uint8)
        else:
            img[y:y+size, x:x+size] = cv2.cvtColor(sa, cv2.COLOR_RGB2BGR)

        fmt = Image.open(io.BytesIO(img_bytes)).format
        if fmt == "PNG":
            ok, enc = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 6])
        else:
            ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return enc.tobytes()

    # ─── Position finder ─────────────────────────────────────────────────────

    def _best_position(
        self,
        img_bytes: bytes,
        width: int,
        height: int,
        min_sz: int,
        max_sz: int,
        margin: int,
        page_id: str
    ) -> Tuple[Optional[Tuple[int, int]], int]:

        img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        size = self._optimal_size(width, height, min_sz, max_sz)
        content_map = self._content_map(gray)
        used = self._used.get(page_id, [])

        # مرحله ۱: بررسی موقعیت‌های از پیش تعریف‌شده
        best_pos, best_score = None, float("inf")
        for x, y in self._candidates(width, height, size, margin).values():
            if y + size > height or x + size > width:
                continue
            if any(self._overlaps(x, y, size, ux, uy, us, margin) for ux, uy, us in used):
                continue

            score = float(np.mean(content_map[y:y+size, x:x+size]))
            brightness = float(np.mean(gray[y:y+size, x:x+size]))

            if brightness > 220 and score < 3.0:
                best_pos, best_score = (x, y), score
                break
            if score < best_score:
                best_pos, best_score = (x, y), score

        # مرحله ۲: اگر موقعیت مناسبی نبود، اسکن کامل
        if best_pos is None or best_score > 10.0:
            step = size // 2
            candidates = []
            for y in range(margin, height - size - margin, step):
                for x in range(margin, width - size - margin, step):
                    if any(self._overlaps(x, y, size, ux, uy, us, margin) for ux, uy, us in used):
                        continue
                    score = float(np.mean(content_map[y:y+size, x:x+size]))
                    brightness = float(np.mean(gray[y:y+size, x:x+size]))
                    candidates.append(((x, y), score, brightness))

            if candidates:
                candidates.sort(key=lambda c: (c[1], -c[2]))
                best_pos, best_score = candidates[0][0], candidates[0][1]

        if best_pos:
            self._used.setdefault(page_id, []).append((best_pos[0], best_pos[1], size))

        return best_pos, size

    # ─── Helpers ─────────────────────────────────────────────────────────────

    @staticmethod
    def _content_map(gray: np.ndarray) -> np.ndarray:
        edges = cv2.Canny(gray, 30, 100)
        mean = cv2.blur(gray, (15, 15))
        mean_sq = cv2.blur(gray.astype(np.float32) ** 2, (15, 15))
        std = np.sqrt(np.abs(mean_sq - mean.astype(np.float32) ** 2)).astype(np.uint8)
        dark = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)[1]
        combined = np.maximum(np.maximum(edges, std), dark)
        return cv2.GaussianBlur(combined, (51, 51), 0)

    @staticmethod
    def _candidates(width: int, height: int, size: int, margin: int) -> dict:
        return {
            "bottom_right":  (width - size - margin,       height - size - margin),
            "bottom_left":   (margin,                       height - size - margin),
            "bottom_center": (width // 2 - size // 2,       height - size - margin),
            "top_right":     (width - size - margin,        margin),
            "top_left":      (margin,                       margin),
            "top_center":    (width // 2 - size // 2,       margin),
            "middle_right":  (width - size - margin,        height // 2 - size // 2),
            "middle_left":   (margin,                       height // 2 - size // 2),
        }

    @staticmethod
    def _overlaps(x1: int, y1: int, s1: int, x2: int, y2: int, s2: int, pad: int) -> bool:
        return not (
            x1 + s1 + pad < x2 - pad or x2 + s2 + pad < x1 - pad or
            y1 + s1 + pad < y2 - pad or y2 + s2 + pad < y1 - pad
        )

    @staticmethod
    def _optimal_size(width: int, height: int, min_sz: int, max_sz: int) -> int:
        d = np.sqrt(width ** 2 + height ** 2)
        ratio = 0.12 if d < 2000 else (0.10 if d < 4000 else 0.08)
        return max(min_sz, min(int(d * ratio), max_sz))

    @staticmethod
    def _prepare_stamp(img: Image.Image, size: int) -> Image.Image:
        if img.mode != "RGBA":
            img = img.convert("RGBA")

        orig = max(img.width, img.height)
        if orig < size * 2:
            f = (size * 2) / orig
            img = img.resize((int(img.width * f), int(img.height * f)), Image.Resampling.LANCZOS)

        ratio = min(size / img.width, size / img.height)
        nw, nh = int(img.width * ratio), int(img.height * ratio)
        img = img.resize((nw, nh), Image.Resampling.LANCZOS)
        img = ImageEnhance.Sharpness(img).enhance(1.3)

        canvas = Image.new("RGBA", (size, size), (255, 255, 255, 0))
        canvas.paste(img, ((size - nw) // 2, (size - nh) // 2), img)
        return canvas
