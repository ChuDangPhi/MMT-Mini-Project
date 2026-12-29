"""Quản lý cấu hình Backend đọc từ file .env và biến môi trường hệ thống."""

from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Toàn bộ tham số cấu hình cho ứng dụng Backend."""

    # Mô hình YOLO
    yolo_model: str = "yolo11n.pt"
    default_confidence: float = 0.25

    # Cấu hình CORS (chỉ cho phép các origin được liệt kê, không dùng "*")
    cors_origins: str = "http://localhost:5173"
    cors_enabled: bool = True

    # Giới hạn upload và xử lý media
    max_image_size_mb: int = 10
    max_video_size_mb: int = 20
    max_video_duration_sec: int = 15
    max_video_dimension: int = 720
    video_detect_stride: int = 1

    # Lưu trữ kết quả tạm và dọn dẹp tự động
    results_dir: str = "tmp/results"
    results_ttl_minutes: int = 30
    results_max_files: int = 50

    # Địa chỉ lắng nghe (Tuần 1: 127.0.0.1:8000)
    host: str = "127.0.0.1"
    port: int = 8000

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        """Tách chuỗi CORS_ORIGINS thành danh sách origin sạch, loại bỏ '*'."""
        origins = [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip() and origin.strip() != "*"
        ]
        return origins

    @property
    def max_image_size_bytes(self) -> int:
        return self.max_image_size_mb * 1024 * 1024

    @property
    def max_video_size_bytes(self) -> int:
        return self.max_video_size_mb * 1024 * 1024

    @property
    def resolved_results_dir(self) -> Path:
        path = Path(self.results_dir)
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return path.resolve()


settings = Settings()
