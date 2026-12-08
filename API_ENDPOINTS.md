# API Endpoints

Base URL: `http://localhost:8000`

## 🏥 Health Check

### GET `/health`
بررسی وضعیت سرویس

**Response:**
```json
{
  "success": true,
  "service": "Document Services API",
  "modules": ["document-generation", "stamp-service"]
}
```

---

## 📄 Document Generation Service

### POST `/api/document/generate`
تولید سند Word/PDF از template

**Parameters:**
- `files` (file[]) - فایل‌های template با فرمت `.docx`
- `data` (string) - JSON object برای جایگذاری متغیرها

**Example:**
```bash
curl -X POST "http://localhost:8000/api/document/generate" \
  -F "files=@template.docx" \
  -F 'data={"customerName":"Ali","nationalCode":"1234567890"}'
```

**Response:** فایل PDF یا ZIP

---

### POST `/api/document/display`
مشابه `/generate` با `Content-Disposition: inline`

---

## 🖊️ Smart Stamp Service

### POST `/api/stamp/add-auto`
افزودن خودکار مهر به سند (هوشمند)

**Parameters:**
- `document` (file) - فایل سند (PDF, JPG, PNG, BMP, TIFF)
- `stamp` (file) - تصویر مهر (PNG, JPG)
- `min_size` (int, optional) - حداقل اندازه مهر (default: 80)
- `max_size` (int, optional) - حداکثر اندازه مهر (default: 200)
- `margin` (int, optional) - فاصله از لبه‌ها (default: 20)

**Example:**
```bash
curl -X POST "http://localhost:8000/api/stamp/add-auto" \
  -F "document=@contract.pdf" \
  -F "stamp=@seal.png" \
  -F "min_size=80" \
  -F "max_size=200" \
  -F "margin=20"
```

**Response:** فایل PDF یا PNG با مهر اضافه شده

---

### POST `/api/stamp/add-multiple-auto`
افزودن چندین مهر به یک سند

**Parameters:**
- `document` (file) - فایل سند
- `stamps` (file[]) - آرایه‌ای از تصاویر مهر
- `min_size` (int, optional)
- `max_size` (int, optional)
- `margin` (int, optional)

**Example:**
```bash
curl -X POST "http://localhost:8000/api/stamp/add-multiple-auto" \
  -F "document=@contract.pdf" \
  -F "stamps=@seal1.png" \
  -F "stamps=@seal2.png"
```

**Response:** فایل با همه مهرها اضافه شده

---

### GET `/api/stamp/health`
بررسی وضعیت سرویس مهر

**Response:**
```json
{
  "status": "healthy",
  "service": "Smart Stamp Service",
  "version": "2.0.0",
  "features": [
    "Auto position detection",
    "PDF and Image support",
    "Multiple stamps",
    "Smart resizing"
  ]
}
```

---

## 📊 Interactive Documentation

بعد از اجرای سرویس:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
