FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/ultralytics \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /app

# Cài thư viện hệ thống tối thiểu:
# - ffmpeg: chuyển mã video kết quả sang H.264 tương thích trình duyệt
# - libglib2.0-0, libgomp1: thư viện runtime cho OpenCV headless & PyTorch CPU
# - curl: dùng cho Docker HEALTHCHECK
# - iproute2: cung cấp lệnh `ss -ltnp` phục vụ kiểm tra socket (Tuần 2 - Câu 4)
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        curl \
        iproute2 \
        libglib2.0-0 \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Tận dụng layer cache: copy requirements.txt và cài thư viện TRƯỚC mã nguồn
COPY requirements.txt ./

# Cài riêng PyTorch/Torchvision bản CPU để giảm ~2.5 GB dung lượng image so với bản CUDA
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install --no-cache-dir -r requirements.txt

# Tải sẵn trọng số yolo11n.pt lúc build để container khởi động nhanh và ổn định
RUN python -c "from ultralytics import YOLO; YOLO('yolo11n.pt')"

# Tạo user không phải root (nguyên tắc tối thiểu đặc quyền) và cấp quyền thư mục làm việc
RUN groupadd --gid 1000 appuser \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash appuser \
    && mkdir -p /app/tmp/results /tmp/ultralytics /tmp/matplotlib \
    && chown -R appuser:appuser /app /tmp/ultralytics /tmp/matplotlib

# Copy mã nguồn ứng dụng sau cùng để giữ nguyên cache thư viện khi sửa code
COPY --chown=appuser:appuser app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
    CMD curl -fsS http://127.0.0.1:${PORT:-8000}/health || exit 1

# Dùng exec để uvicorn làm PID 1 nhận SIGTERM gọn; lắng nghe 0.0.0.0 và hỗ trợ biến PORT cho cả Tuần 2 & 3
CMD ["sh", "-c", "exec uvicorn app.main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8000}"]
