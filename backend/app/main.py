"""Điểm khởi chạy chính của Backend FastAPI + YOLO (MMT Mini Project)."""

import logging
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

logger = logging.getLogger(__name__)

from .config import settings
from .detector import YoloDetector
from .schemas import (
    HealthResponse,
    ImageDetectResponse,
    LimitsInfo,
    VideoDetectResponse,
)
from .storage import ResultStorage
from .validators import (
    read_upload_limited,
    validate_and_decode_image,
    validate_confidence,
    validate_video_magic,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Nạp mô hình YOLO và khởi tạo kho kết quả tạm 1 lần duy nhất khi server bật."""
    app.state.storage = ResultStorage(
        results_dir=settings.resolved_results_dir,
        ttl_minutes=settings.results_ttl_minutes,
        max_files=settings.results_max_files,
    )
    app.state.detector = YoloDetector(settings.yolo_model)
    yield


app = FastAPI(
    title="YOLO Object Detection API — MMT Mini Project",
    description="API phát hiện đối tượng trong ảnh (JPG/PNG) và video ngắn (MP4) bằng Ultralytics YOLO.",
    version="1.0.0",
    lifespan=lifespan,
)

# Bật/tắt CORS linh hoạt bằng biến CORS_ENABLED trong .env (phục vụ thí nghiệm Tuần 1 - Câu 2)
if settings.cors_enabled:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Bắt mọi lỗi không lường trước để trả JSON 500 rõ ràng, không làm sập server."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Đã xảy ra lỗi nội bộ trên máy chủ trong quá trình xử lý."},
    )


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(request: Request) -> HealthResponse:
    """Kiểm tra tình trạng server, trạng thái nạp mô hình YOLO và các giới hạn hiện hành."""
    detector: YoloDetector = request.app.state.detector
    return HealthResponse(
        status="ok",
        model_name=detector.model_name,
        model_loaded=detector.model_loaded,
        cors_enabled=settings.cors_enabled,
        allowed_origins=settings.cors_origins_list if settings.cors_enabled else [],
        limits=LimitsInfo(
            max_image_size_mb=settings.max_image_size_mb,
            max_video_size_mb=settings.max_video_size_mb,
            max_video_duration_sec=settings.max_video_duration_sec,
            max_video_dimension=settings.max_video_dimension,
        ),
    )


@app.post("/api/detect/image", response_model=ImageDetectResponse, tags=["Detection"])
async def detect_image_endpoint(
    request: Request,
    file: UploadFile = File(..., description="File ảnh JPG, JPEG hoặc PNG (tối đa 10 MB)"),
    confidence: Optional[float] = Form(
        default=None,
        description="Ngưỡng độ tin cậy từ 0.05 đến 1.0 (mặc định đọc từ cấu hình)",
    ),
) -> ImageDetectResponse:
    """Nhận ảnh qua multipart/form-data, xác thực an toàn, chạy YOLO và trả kết quả JSON + URL ảnh."""
    conf = validate_confidence(
        settings.default_confidence if confidence is None else confidence
    )

    raw_bytes = await read_upload_limited(
        upload=file,
        max_bytes=settings.max_image_size_bytes,
        max_mb=settings.max_image_size_mb,
        media_label="ảnh",
    )
    img_format, pil_image = validate_and_decode_image(raw_bytes)

    storage: ResultStorage = request.app.state.storage
    detector: YoloDetector = request.app.state.detector

    storage.cleanup()
    out_ext = ".png" if img_format == "png" else ".jpg"
    result_filename, output_path = storage.generate_output_path("img", out_ext)

    # Chạy suy luận CPU-bound trong threadpool để không làm treo event loop của FastAPI
    detection_data = await run_in_threadpool(
        detector.detect_image,
        pil_image,
        conf,
        output_path,
    )

    return ImageDetectResponse(
        filename=file.filename or "upload",
        confidence_threshold=conf,
        result_filename=result_filename,
        result_url=f"/api/results/{result_filename}",
        **detection_data,
    )


@app.post("/api/detect/video", response_model=VideoDetectResponse, tags=["Detection"])
async def detect_video_endpoint(
    request: Request,
    file: UploadFile = File(..., description="File video ngắn MP4 (tối đa 20 MB, 15 giây)"),
    confidence: Optional[float] = Form(
        default=None,
        description="Ngưỡng độ tin cậy từ 0.05 đến 1.0",
    ),
) -> VideoDetectResponse:
    """Nhận video ngắn MP4, chạy YOLO từng khung hình, xuất H.264 và trả thống kê tổng hợp."""
    conf = validate_confidence(
        settings.default_confidence if confidence is None else confidence
    )

    raw_bytes = await read_upload_limited(
        upload=file,
        max_bytes=settings.max_video_size_bytes,
        max_mb=settings.max_video_size_mb,
        media_label="video",
    )
    validate_video_magic(raw_bytes)

    storage: ResultStorage = request.app.state.storage
    detector: YoloDetector = request.app.state.detector

    storage.cleanup()
    result_filename, output_path = storage.generate_output_path("vid", ".mp4")

    # Lưu video gốc vào file tạm để OpenCV đọc, rồi xóa sạch sau khi xử lý xong
    tmp_input_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_in:
            tmp_in.write(raw_bytes)
            tmp_input_path = Path(tmp_in.name)

        video_data = await run_in_threadpool(
            detector.detect_video,
            tmp_input_path,
            output_path,
            conf,
            settings.max_video_duration_sec,
            settings.max_video_dimension,
            settings.video_detect_stride,
        )
    finally:
        if tmp_input_path is not None:
            tmp_input_path.unlink(missing_ok=True)

    return VideoDetectResponse(
        filename=file.filename or "upload.mp4",
        confidence_threshold=conf,
        result_filename=result_filename,
        result_url=f"/api/results/{result_filename}",
        **video_data,
    )


@app.get("/api/results/{filename}", tags=["Results"])
def get_result_file(filename: str, request: Request) -> FileResponse:
    """Phục vụ ảnh hoặc video kết quả tạm thời sau khi đã kiểm tra an toàn đường dẫn."""
    storage: ResultStorage = request.app.state.storage
    safe_path, media_type = storage.resolve_safe_path(filename)
    return FileResponse(path=safe_path, media_type=media_type, filename=safe_path.name)
