# === Giai đoạn 1: Xuất mô hình Ultralytics YOLO11n (.pt -> .onnx) ===
# Chỉ chạy lúc build để không mang PyTorch (~2.5 GB đĩa / ~400 MB RAM) vào container runtime
FROM python:3.11-slim AS exporter

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/ultralytics \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /export

RUN apt-get update && apt-get install -y --no-install-recommends \
        libglib2.0-0 \
        libgomp1 \
        libgl1 \
        libxcb1 \
    && rm -rf /var/lib/apt/lists/*

# Khóa PyTorch 2.5.1 CPU (ổn định tuyệt đối với legacy ONNX exporter + Ultralytics 8.3.133)
# Gỡ opencv-python bản GUI do ultralytics tự kéo theo để giữ bản headless sạch lỗi X11/libxcb
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 torchvision==0.20.1 \
    && pip install --no-cache-dir ultralytics==8.3.133 onnx==1.17.0 \
    && pip uninstall -y opencv-python \
    && pip install --no-cache-dir opencv-python-headless==4.11.0.86

# Tải trọng số pretrained chính thức của Ultralytics YOLO11n, lưu tên lớp COCO và xuất sang ONNX (640x640)
RUN python -c "import json; from ultralytics import YOLO, settings; settings.update({'sync': False}); m = YOLO('yolo11n.pt'); open('/export/yolo11n_names.json', 'w', encoding='utf-8').write(json.dumps(m.names)); m.export(format='onnx', imgsz=640, opset=17, dynamic=False, simplify=False, nms=False)"

# === Giai đoạn 2: Runtime siêu nhẹ bằng ONNX Runtime (ổn định tuyệt đối dưới 512 MB RAM / 0.1 CPU) ===
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MALLOC_ARENA_MAX=2 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    VECLIB_MAXIMUM_THREADS=1 \
    OPENCV_FOR_THREADS_NUM=1

WORKDIR /app

# Cài thư viện hệ thống tối thiểu:
# - ffmpeg: chuyển mã video kết quả sang H.264 tương thích trình duyệt
# - libglib2.0-0, libgomp1: runtime cho OpenCV headless & ONNX Runtime CPU
# - curl: dùng cho Docker HEALTHCHECK
# - iproute2: cung cấp lệnh `ss -ltnp` phục vụ kiểm tra socket (Tuần 2 - Câu 4)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    iproute2 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Tận dụng layer cache: copy requirements-docker.txt và cài thư viện TRƯỚC mã nguồn
COPY requirements-docker.txt ./
RUN pip install --no-cache-dir -r requirements-docker.txt

# Copy duy nhất mô hình ONNX (~10.5 MB) và danh sách 80 lớp COCO từ Giai đoạn 1 và kiểm tra nạp ngay lúc build
COPY --from=exporter /export/yolo11n.onnx /app/yolo11n.onnx
COPY --from=exporter /export/yolo11n_names.json /app/yolo11n_names.json
RUN python -c "import cv2, onnxruntime as ort; s = ort.InferenceSession('/app/yolo11n.onnx', providers=['CPUExecutionProvider']); print('[BUILD] Verified cv2', cv2.__version__, 'ONNX:', s.get_inputs()[0].shape, s.get_outputs()[0].shape)"

# Tạo user không phải root (nguyên tắc tối thiểu đặc quyền) và cấp quyền thư mục làm việc
RUN groupadd --gid 1000 appuser \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash appuser \
    && mkdir -p /app/tmp/results \
    && chown -R appuser:appuser /app

# Copy mã nguồn ứng dụng sau cùng để giữ nguyên cache thư viện khi sửa code
COPY --chown=appuser:appuser app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD curl -fsS http://127.0.0.1:${PORT:-8000}/health || exit 1

# Dùng exec để uvicorn làm PID 1 nhận SIGTERM gọn; lắng nghe 0.0.0.0 và hỗ trợ biến PORT động (Render = 10000)
CMD ["sh", "-c", "echo \"[BOOT] Starting uvicorn on ${HOST:-0.0.0.0}:${PORT:-8000}\" && exec uvicorn app.main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8000} --workers 1"]
