"""Xác thực đầu vào 3 lớp: kích thước stream (413), Magic Bytes (415), nội dung & tham số (400)."""

import io
import math
from typing import Optional, Tuple

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

CHUNK_SIZE = 1024 * 1024  # Đọc từng khúc 1 MB để không làm tràn RAM

# Chữ ký nhị phân (Magic Bytes) ở phần đầu file
JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def validate_confidence(confidence: float) -> float:
    """Kiểm tra ngưỡng độ tin cậy nằm trong khoảng hợp lệ [0.05, 1.0]."""
    if math.isnan(confidence) or math.isinf(confidence) or not (0.05 <= confidence <= 1.0):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ngưỡng độ tin cậy (confidence) phải nằm trong khoảng từ 0.05 đến 1.0.",
        )
    return round(float(confidence), 3)


async def read_upload_limited(
    upload: UploadFile,
    max_bytes: int,
    max_mb: int,
    media_label: str,
) -> bytes:
    """Đọc dữ liệu upload theo từng chunk; ngắt ngay với mã 413 nếu vượt giới hạn."""
    buffer = bytearray()
    while True:
        chunk = await upload.read(CHUNK_SIZE)
        if not chunk:
            break
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"Kích thước {media_label} vượt quá giới hạn cho phép "
                    f"({max_mb} MB)."
                ),
            )

    if len(buffer) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File {media_label} tải lên bị rỗng (0 byte).",
        )

    return bytes(buffer)


def detect_image_magic(data: bytes) -> Optional[str]:
    """Nhận diện định dạng ảnh thật từ các byte đầu tiên (không tin đuôi file hay Content-Type)."""
    if data.startswith(JPEG_MAGIC):
        return "jpeg"
    if data.startswith(PNG_MAGIC):
        return "png"
    return None


def detect_mp4_magic(data: bytes) -> bool:
    """Kiểm tra box 'ftyp' ở byte thứ 4..7 của chuẩn ISO Base Media (MP4)."""
    return len(data) >= 12 and data[4:8] == b"ftyp"


def validate_and_decode_image(data: bytes) -> Tuple[str, Image.Image]:
    """Xác thực Magic Bytes (415) và giải mã ảnh thực tế bằng Pillow (400 nếu hỏng)."""
    img_format = detect_image_magic(data)
    if img_format is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                "Định dạng file không được hỗ trợ hoặc bị giả mạo. "
                "Chỉ chấp nhận ảnh JPG, JPEG hoặc PNG hợp lệ."
            ),
        )

    try:
        # Bước 1: kiểm tra cấu trúc file ảnh không bị hỏng
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()

        # Bước 2: mở lại để đọc pixel và tự xoay đúng chiều EXIF (ảnh chụp từ điện thoại)
        with Image.open(io.BytesIO(data)) as img:
            normalized = ImageOps.exif_transpose(img).convert("RGB")
            return img_format, normalized
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File ảnh bị hỏng hoặc không thể giải mã.",
        ) from exc


def validate_video_magic(data: bytes) -> None:
    """Xác thực Magic Bytes của file MP4 (trả 415 nếu giả mạo hoặc sai định dạng)."""
    if not detect_mp4_magic(data):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                "Định dạng video không được hỗ trợ hoặc bị giả mạo. "
                "Chỉ chấp nhận file video MP4 hợp lệ."
            ),
        )
