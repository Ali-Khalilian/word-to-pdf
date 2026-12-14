# اگر مشکل دسترسی به Docker Hub داشتی، می‌تونی از mirror استفاده کنی:
# FROM docker.arvancloud.ir/python:3.11-slim
FROM python:3.11-slim

# نصب وابستگی‌های سیستمی برای OpenCV و image processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# نصب وابستگی‌های Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# کپی پروژه
COPY . .

# ایجاد پوشه‌های ضروری
RUN mkdir -p /app/logs /app/temp

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
