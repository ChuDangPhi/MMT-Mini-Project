"""Module bọc mô hình Ultralytics YOLO: nạp 1 lần, nhận diện ảnh & video chuẩn H.264."""

import shutil
import subprocess
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import imageio_ffmpeg
from fastapi import HTTPException, status
from PIL import Image
from ultralytics import YOLO

from .schemas import DetectionItem, VideoClassSummary


def _compute_even_dimensions(width: int, height: int, max_dimension: int) -> Tuple[int, int]:
    """Thu nhỏ khung hình theo tỷ lệ (cạnh dài <= max_dimension) và làm chẵn cho H.264."""
    scale = 1.0
    longest = max(width, height)
    if longest > max_dimension:
        scale = max_dimension / float(longest)

    new_w = max(2, int(round(width * scale)))
    new_h = max(2, int(round(height * scale)))

    # Codec H.264 (yuv420p) yêu cầu chiều rộng và chiều cao là số chẵn
    if new_w % 2 != 0:
        new_w -= 1
    if new_h % 2 != 0:
        new_h -= 1
    return new_w, new_h


def _get_ffmpeg_binary() -> str:
    """Ưu tiên ffmpeg của hệ thống; dự phòng bằng binary đi kèm imageio-ffmpeg."""
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def _transcode_to_h264(raw_mp4: Path, final_mp4: Path) -> None:
    """Chuyển mã video từ mp4v sang H.264 (yuv420p + faststart) để trình duyệt phát trực tiếp."""
    ffmpeg_bin = _get_ffmpeg_binary()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(raw_mp4),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(final_mp4),
    ]
    completed = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if completed.returncode != 0 or not final_mp4.is_file():
        # Nếu vì lý do nào đó libx264 không khả dụng, giữ lại file gốc thay vì crash
        shutil.copyfile(raw_mp4, final_mp4)


class YoloDetector:
    """Quản lý mô hình Ultralytics YOLO được nạp duy nhất một lần khi khởi động server."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self.model = YOLO(model_name)
        self.model_loaded = True

    def detect_image(
        self,
        image: Image.Image,
        confidence: float,
        output_path: Path,
    ) -> Dict[str, Any]:
        """Chạy YOLO trên ảnh RGB, vẽ khung kết quả và lưu xuống output_path."""
        start = time.perf_counter()
        width, height = image.size

        results = self.model.predict(source=image, conf=confidence, verbose=False)
        result = results[0]

        detections: List[DetectionItem] = []
        counts_counter: Counter = Counter()

        boxes = result.boxes
        if boxes is not None and len(boxes) > 0:
            cls_list = boxes.cls.tolist()
            conf_list = boxes.conf.tolist()
            xyxy_list = boxes.xyxy.tolist()
            for cls_idx, conf_val, coords in zip(cls_list, conf_list, xyxy_list):
                class_id = int(cls_idx)
                class_name = str(result.names[class_id])
                counts_counter[class_name] += 1
                detections.append(
                    DetectionItem(
                        class_id=class_id,
                        class_name=class_name,
                        confidence=round(float(conf_val), 4),
                        bbox=[round(float(c), 2) for c in coords],
                    )
                )

        # Sắp xếp danh sách đối tượng theo độ tin cậy giảm dần
        detections.sort(key=lambda item: item.confidence, reverse=True)

        # Vẽ khung chữ nhật + nhãn + độ tin cậy (result.plot() trả mảng BGR của OpenCV)
        annotated_bgr = result.plot()
        cv2.imwrite(str(output_path), annotated_bgr)

        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        sorted_counts = dict(counts_counter.most_common())

        return {
            "width": width,
            "height": height,
            "total_objects": len(detections),
            "counts": sorted_counts,
            "detections": detections,
            "processing_time_ms": elapsed_ms,
        }

    def detect_video(
        self,
        input_path: Path,
        output_path: Path,
        confidence: float,
        max_duration_sec: int,
        max_dimension: int,
    ) -> Dict[str, Any]:
        """Xử lý từng khung hình video MP4 bằng YOLO và xuất video H.264 cho trình duyệt."""
        start = time.perf_counter()

        cap = cv2.VideoCapture(str(input_path))
        if not cap.isOpened():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể mở file video MP4 (file có thể bị hỏng hoặc codec không hỗ trợ).",
            )

        raw_temp_path = None
        writer = None
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            if fps <= 0.0 or fps > 120.0:
                fps = 25.0

            orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            reported_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

            if orig_w <= 0 or orig_h <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Không đọc được kích thước khung hình từ file video.",
                )

            if reported_frames > 0:
                reported_duration = reported_frames / fps
                if reported_duration > max_duration_sec + 0.5:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Thời lượng video ({reported_duration:.1f}s) vượt quá giới hạn "
                            f"cho phép ({max_duration_sec}s)."
                        ),
                    )

            out_w, out_h = _compute_even_dimensions(orig_w, orig_h, max_dimension)
            need_resize = (out_w != orig_w) or (out_h != orig_h)
            max_allowed_frames = int((max_duration_sec + 0.5) * fps)

            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_raw:
                raw_temp_path = Path(tmp_raw.name)

            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(raw_temp_path), fourcc, fps, (out_w, out_h))
            if not writer.isOpened():
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Không khởi tạo được bộ ghi video trên server.",
                )

            total_per_class: Counter = Counter()
            max_per_frame: Dict[str, int] = defaultdict(int)
            frames_present: Counter = Counter()
            frames_processed = 0

            while True:
                ok, frame = cap.read()
                if not ok:
                    break

                frames_processed += 1
                if frames_processed > max_allowed_frames:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Thời lượng video thực tế vượt quá giới hạn cho phép ({max_duration_sec}s).",
                    )

                if need_resize:
                    frame = cv2.resize(frame, (out_w, out_h), interpolation=cv2.INTER_AREA)

                results = self.model.predict(source=frame, conf=confidence, verbose=False)
                result = results[0]

                frame_counts: Counter = Counter()
                boxes = result.boxes
                if boxes is not None and len(boxes) > 0:
                    for cls_idx in boxes.cls.tolist():
                        class_name = str(result.names[int(cls_idx)])
                        frame_counts[class_name] += 1

                for cls_name, cnt in frame_counts.items():
                    total_per_class[cls_name] += cnt
                    frames_present[cls_name] += 1
                    if cnt > max_per_frame[cls_name]:
                        max_per_frame[cls_name] = cnt

                annotated_frame = result.plot()
                writer.write(annotated_frame)

            if frames_processed == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Video không có khung hình hợp lệ nào để xử lý.",
                )

            writer.release()
            writer = None
            cap.release()
            cap = None

            # Chuyển mã sang H.264 để mọi trình duyệt web phát mượt trong thẻ <video>
            _transcode_to_h264(raw_temp_path, output_path)

            duration_sec = round(frames_processed / fps, 2)
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

            summary: List[VideoClassSummary] = [
                VideoClassSummary(
                    class_name=cls_name,
                    total_detections=total_cnt,
                    max_per_frame=max_per_frame[cls_name],
                    frames_present=frames_present[cls_name],
                )
                for cls_name, total_cnt in total_per_class.most_common()
            ]

            return {
                "width": out_w,
                "height": out_h,
                "fps": round(fps, 2),
                "duration_sec": duration_sec,
                "frames_processed": frames_processed,
                "total_detections": sum(total_per_class.values()),
                "counts": dict(total_per_class.most_common()),
                "summary": summary,
                "processing_time_ms": elapsed_ms,
            }
        finally:
            if writer is not None:
                writer.release()
            if cap is not None:
                cap.release()
            if raw_temp_path is not None:
                raw_temp_path.unlink(missing_ok=True)
