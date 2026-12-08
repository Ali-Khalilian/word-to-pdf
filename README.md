# Document Services API — Python

یک API یکپارچه برای مدیریت اسناد با دو سرویس اصلی:
1. **Document Generation** - تولید اسناد Word از template
2. **Smart Stamp** - افزودن هوشمند مهر به اسناد

## 🚀 ویژگی‌ها

### 📄 Document Generation Service
- تولید اسناد Word با استفاده از template
- پشتیبانی از متغیرها با `{{variableName}}`
- تبدیل اختیاری به PDF
- ایجاد ZIP برای چند فایل
- پشتیبانی از چند PSP (saman, parsian, sadad, pardakhtnovin)

### 🖊️ Smart Stamp Service
- **تشخیص خودکار فضای خالی** با OpenCV
- پشتیبانی از PDF و تصویر (JPG, PNG, BMP, TIFF)
- **ریسایز هوشمند** نسبت به سایز سند
- افزودن چندین مهر به یک سند
- حفظ شفافیت (PNG transparency)

## تکنولوژی‌ها

| کتابخانه | استفاده |
|---------|---------|
| FastAPI + Uvicorn | HTTP API Framework |
| python-docx | Word document processing |
| PyMuPDF | PDF processing |
| OpenCV | تشخیص فضای خالی |
| Pillow | Image processing |
| NumPy | محاسبات تصویری |

## نصب و راه‌اندازی

### پیش‌نیازها
- Python 3.10+
- LibreOffice (فقط برای تبدیل به PDF در Document Service)

### Windows

1. نصب Python
2. نصب LibreOffice (اختیاری): https://www.libreoffice.org/download/download-libreoffice/
3. ایجاد محیط مجازی:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

4. تنظیم مسیر LibreOffice در `.env` (در صورت نیاز):

```env
LIBREOFFICE_PATH=C:\Program Files\LibreOffice\program\soffice.exe
```

5. اجرا:

```powershell
python main.py
```

سرویس روی http://localhost:8000 اجرا می‌شود
- مستندات API: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

---

## 📚 API Documentation

### سرویس تولید اسناد

#### `POST /api/document/generate`

تولید سند Word/PDF از template

**پارامترها:**
- `psp` (string) - کلید PSP (مثلاً `saman`)
- `forms` (string) - نام فرم‌ها (کاما-separated یا JSON array)
- `files` (file[]) - فایل‌های template با فرمت `.docx`
- `data` (string) - JSON object برای جایگذاری متغیرها
- `convertToPdf` (boolean) - تبدیل به PDF

**مثال:**
```powershell
curl.exe -X POST http://localhost:8000/api/document/generate `
  -F "psp=saman" `
  -F "forms=contract" `
  -F 'data={"customerName":"Ali","nationalCode":"1234567890"}' `
  -F "files=@template.docx"
```

#### `POST /api/document/display`

مشابه `/generate` با `Content-Disposition: inline`

---

### سرویس مهر هوشمند

#### `POST /api/stamp/add-auto`

افزودن خودکار مهر به سند (بدون نیاز به تعیین موقعیت)

**پارامترها:**
- `document` (file) - فایل سند (PDF, JPG, PNG, BMP, TIFF)
- `stamp` (file) - تصویر مهر (PNG, JPG)
- `min_size` (int) - حداقل اندازه مهر (پیکسل) - پیش‌فرض: 80
- `max_size` (int) - حداکثر اندازه مهر (پیکسل) - پیش‌فرض: 200
- `margin` (int) - فاصله از لبه‌ها (پیکسل) - پیش‌فرض: 20

**مثال:**
```bash
curl -X POST "http://localhost:8000/api/stamp/add-auto" \
  -F "document=@contract.pdf" \
  -F "stamp=@seal.png"
```

**Python Client:**
```python
import requests

files = {
    'document': open('contract.pdf', 'rb'),
    'stamp': open('seal.png', 'rb')
}

response = requests.post(
    'http://localhost:8000/api/stamp/add-auto',
    files=files
)

with open('stamped_contract.pdf', 'wb') as f:
    f.write(response.content)
```

#### `POST /api/stamp/add-multiple-auto`

افزودن چندین مهر به یک سند

**پارامترها:**
- `document` (file) - فایل سند
- `stamps` (file[]) - آرایه‌ای از تصاویر مهر
- `min_size`, `max_size`, `margin` - مشابه endpoint قبلی

**مثال:**
```bash
curl -X POST "http://localhost:8000/api/stamp/add-multiple-auto" \
  -F "document=@contract.pdf" \
  -F "stamps=@seal1.png" \
  -F "stamps=@seal2.png"
```

---

## 🧠 الگوریتم Smart Stamp

1. **تبدیل به تصویر**: صفحه سند به تصویر تبدیل می‌شود
2. **Edge Detection**: با OpenCV لبه‌ها و نواحی پر محتوا شناسایی می‌شوند
3. **تحلیل فضاها**: تراکم محتوا در گوشه‌های مختلف محاسبه می‌شود
4. **انتخاب بهترین موقعیت**: ناحیه با کمترین تراکم (خالی‌ترین)
5. **ریسایز هوشمند**: 10% کوچکترین ضلع سند
6. **اعمال مهر**: با حفظ شفافیت

### اولویت موقعیت‌ها:
1. 🔵 پایین راست
2. 🟢 پایین چپ
3. 🟡 بالا راست
4. 🔴 بالا چپ
5. 🟣 پایین وسط

---

## ⚙️ تنظیمات (`.env`)

```env
# Server
PORT=8000
HOST=0.0.0.0

# CORS
CORS_ORIGIN=*

# Upload
MAX_UPLOAD_SIZE_MB=10

# LibreOffice (for PDF conversion)
LIBREOFFICE_PATH=C:\Program Files\LibreOffice\program\soffice.exe
PDF_CONVERSION_TIMEOUT=30
```

---

## 📖 نکات مهم

### Word Templates
متغیرها را با این فرمت در Word اضافه کنید:
```
{{customerName}}
{{nationalCode}}
{{phone}}
{{address}}
```

### فرمت‌های پشتیبانی شده
- **Document Service**: `.docx` (templates), `.pdf` (output)
- **Stamp Service**: 
  - اسناد: PDF, JPG, PNG, BMP, TIFF
  - مهر: PNG (با شفافیت), JPG, JPEG

### محدودیت‌ها
- فایل‌های `.doc` قدیمی پشتیبانی نمی‌شوند (ابتدا به `.docx` تبدیل کنید)
- حداکثر سایز آپلود: 10MB (قابل تنظیم در `.env`)

---

## 🔧 Development

```bash
# نصب dependencies
pip install -r requirements.txt

# اجرا با auto-reload
uvicorn app.main:app --reload --port 8000
```

## لایسنس
MIT
