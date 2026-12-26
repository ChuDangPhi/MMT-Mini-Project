"""Quản lý lưu trữ kết quả tạm thời, đặt tên UUID, chống Path Traversal và tự động dọn dẹp."""

import re
import time
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, status

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".mp4": "video/mp4",
}


class ResultStorage:
    """Quản lý vòng đời các file ảnh/video kết quả tạm thời trong RESULTS_DIR."""

    def __init__(self, results_dir: Path, ttl_minutes: int, max_files: int) -> None:
        self.results_dir = results_dir.resolve()
        self.ttl_seconds = ttl_minutes * 60
        self.max_files = max_files
        self.results_dir.mkdir(parents=True, exist_ok=True)

    def generate_output_path(self, prefix: str, extension: str) -> Tuple[str, Path]:
        """Sinh tên file duy nhất bằng UUID để tránh ghi đè khi có nhiều request cùng lúc."""
        ext = extension if extension.startswith(".") else f".{extension}"
        filename = f"{prefix}_{uuid.uuid4().hex}{ext.lower()}"
        return filename, self.results_dir / filename

    def cleanup(self) -> int:
        """Xóa các file quá thời hạn TTL hoặc vượt quá số lượng tối đa cho phép."""
        removed = 0
        now = time.time()
        files = [p for p in self.results_dir.iterdir() if p.is_file()]

        # 1. Xóa file đã quá thời gian lưu tạm (TTL)
        remaining = []
        for file_path in files:
            try:
                age = now - file_path.stat().st_mtime
                if age > self.ttl_seconds:
                    file_path.unlink(missing_ok=True)
                    removed += 1
                else:
                    remaining.append(file_path)
            except OSError:
                continue

        # 2. Nếu vẫn vượt quá RESULTS_MAX_FILES, xóa bớt các file cũ nhất trước
        if len(remaining) > self.max_files:
            remaining.sort(key=lambda p: p.stat().st_mtime)
            excess = len(remaining) - self.max_files
            for old_file in remaining[:excess]:
                try:
                    old_file.unlink(missing_ok=True)
                    removed += 1
                except OSError:
                    continue

        return removed

    def resolve_safe_path(self, filename: str) -> Tuple[Path, str]:
        """Xác thực tên file và ngăn chặn lỗ hổng Path Traversal (VD: ../../.env)."""
        if (
            not filename
            or Path(filename).name != filename
            or ".." in filename
            or not SAFE_FILENAME_RE.match(filename)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tên file kết quả không hợp lệ.",
            )

        candidate = (self.results_dir / filename).resolve()
        if candidate.parent != self.results_dir:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Đường dẫn truy cập không được phép.",
            )

        if not candidate.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy file kết quả (có thể đã bị xóa do hết hạn).",
            )

        media_type = MEDIA_TYPES.get(candidate.suffix.lower(), "application/octet-stream")
        return candidate, media_type
