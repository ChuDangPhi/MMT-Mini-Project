"""Bộ kiểm thử tự động cho Backend FastAPI + YOLO (Tuần 1)."""

import io
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


def _make_sample_jpeg(width: int = 320, height: int = 240) -> bytes:
    """Tạo ảnh JPEG hợp lệ trong bộ nhớ để kiểm thử nhanh."""
    img = Image.new("RGB", (width, height), color=(120, 180, 220))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _make_sample_mp4(tmp_path: Path, frames: int = 10, fps: float = 10.0) -> bytes:
    """Tạo một video MP4 ngắn (1 giây) hợp lệ để kiểm thử pipeline video."""
    video_path = tmp_path / "sample.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(video_path), fourcc, fps, (320, 240))
    for i in range(frames):
        frame = np.full((240, 320, 3), (i * 20 % 255, 100, 150), dtype=np.uint8)
        writer.write(frame)
    writer.release()
    return video_path.read_bytes()


@pytest.fixture(scope="module")
def client():
    """Khởi tạo TestClient kèm lifespan (nạp mô hình YOLO 1 lần cho cả bộ test)."""
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True
    assert body["limits"]["max_image_size_mb"] == 10
    assert body["limits"]["max_video_size_mb"] == 20


def test_detect_image_success_and_fetch_result(client: TestClient):
    jpeg_bytes = _make_sample_jpeg()
    res = client.post(
        "/api/detect/image",
        files={"file": ("test_sample.jpg", jpeg_bytes, "image/jpeg")},
        data={"confidence": "0.25"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["width"] == 320
    assert body["height"] == 240
    assert body["processing_time_ms"] >= 0
    assert body["result_url"].startswith("/api/results/img_")

    # Kiểm tra tải ảnh kết quả qua GET /api/results/{filename}
    img_res = client.get(body["result_url"])
    assert img_res.status_code == 200
    assert img_res.headers["content-type"].startswith("image/")
    assert len(img_res.content) > 0


def test_detect_image_fake_txt_renamed_to_jpg_returns_415(client: TestClient):
    """Câu 3: File .txt đổi đuôi thành .jpg phải bị phát hiện qua Magic Bytes và trả 415."""
    fake_bytes = b"Day la file van ban thuan, khong phai anh JPEG!"
    res = client.post(
        "/api/detect/image",
        files={"file": ("fake_image.jpg", fake_bytes, "image/jpeg")},
    )
    assert res.status_code == 415


def test_detect_image_corrupted_jpeg_header_returns_400(client: TestClient):
    """Ảnh có Magic Bytes JPEG nhưng dữ liệu bên trong bị hỏng phải trả 400."""
    corrupted = b"\xff\xd8\xff\xe0" + b"not-a-valid-jpeg-body"
    res = client.post(
        "/api/detect/image",
        files={"file": ("broken.jpg", corrupted, "image/jpeg")},
    )
    assert res.status_code == 400


def test_detect_image_oversized_returns_413(client: TestClient):
    """Câu 3: File ảnh vượt quá 10 MB phải trả 413 Content Too Large."""
    oversized = b"\xff\xd8\xff" + (b"\x00" * (10 * 1024 * 1024 + 1024))
    res = client.post(
        "/api/detect/image",
        files={"file": ("huge.jpg", oversized, "image/jpeg")},
    )
    assert res.status_code == 413


def test_detect_image_invalid_confidence_returns_400(client: TestClient):
    jpeg_bytes = _make_sample_jpeg()
    res = client.post(
        "/api/detect/image",
        files={"file": ("sample.jpg", jpeg_bytes, "image/jpeg")},
        data={"confidence": "1.5"},
    )
    assert res.status_code == 400


def test_detect_video_success_and_fake_video_415(client: TestClient, tmp_path: Path):
    # File giả mạo MP4 -> 415
    fake_res = client.post(
        "/api/detect/video",
        files={"file": ("fake.mp4", b"plain text pretending to be mp4", "video/mp4")},
    )
    assert fake_res.status_code == 415

    # Video MP4 hợp lệ ngắn -> 200 & phát được từ /api/results/...
    mp4_bytes = _make_sample_mp4(tmp_path)
    res = client.post(
        "/api/detect/video",
        files={"file": ("short_clip.mp4", mp4_bytes, "video/mp4")},
        data={"confidence": "0.25"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["frames_processed"] == 10
    assert body["result_url"].startswith("/api/results/vid_")

    vid_res = client.get(body["result_url"])
    assert vid_res.status_code == 200
    assert vid_res.headers["content-type"] == "video/mp4"


def test_results_path_traversal_blocked(client: TestClient):
    """Đảm bảo không thể lợi dụng /api/results/{filename} để đọc file ngoài thư mục kết quả."""
    res1 = client.get("/api/results/..%2F..%2F.env")
    assert res1.status_code in (400, 404)

    res2 = client.get("/api/results/does_not_exist_12345.jpg")
    assert res2.status_code == 404
