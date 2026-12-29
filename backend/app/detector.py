"""Module suy luận YOLO tối ưu: nạp 1 lần, tự chọn ONNX Runtime (nhẹ RAM/nhanh CPU) hoặc Ultralytics PyTorch."""

import ast
import gc
import json
import shutil
import subprocess
import tempfile
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import imageio_ffmpeg
import numpy as np
from fastapi import HTTPException, status
from PIL import Image

from .schemas import DetectionItem, VideoClassSummary

# Hạn chế thread OpenCV để không phình RAM trên container CPU chia sẻ (Render Free 512 MB)
cv2.setNumThreads(1)

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Bảng màu phân biệt cho các lớp COCO (BGR)
_PALETTE = [
    (56, 56, 255),
    (151, 157, 255),
    (31, 112, 255),
    (29, 178, 255),
    (49, 210, 207),
    (10, 249, 72),
    (23, 204, 146),
    (134, 219, 61),
    (52, 147, 26),
    (187, 212, 0),
    (168, 153, 44),
    (255, 194, 0),
    (147, 69, 52),
    (255, 115, 100),
    (236, 24, 0),
    (255, 56, 132),
    (133, 0, 82),
    (255, 56, 203),
    (200, 149, 255),
    (199, 55, 255),
]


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
    """Chuyển mã video từ mp4v sang H.264 (1 thread, tiết kiệm RAM cho Cloud 512 MB)."""
    ffmpeg_bin = _get_ffmpeg_binary()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(raw_mp4),
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "26",
        "-threads",
        "1",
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


def _letterbox(
    bgr: np.ndarray, target_size: int
) -> Tuple[np.ndarray, float, int, int]:
    """Co giãn giữ tỷ lệ về khung vuông target_size x target_size kèm viền xám (114, 114, 114)."""
    orig_h, orig_w = bgr.shape[:2]
    scale = min(target_size / float(orig_w), target_size / float(orig_h))
    new_w = max(1, int(round(orig_w * scale)))
    new_h = max(1, int(round(orig_h * scale)))

    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    resized = cv2.resize(bgr, (new_w, new_h), interpolation=interp)

    pad_left = (target_size - new_w) // 2
    pad_right = target_size - new_w - pad_left
    pad_top = (target_size - new_h) // 2
    pad_bottom = target_size - new_h - pad_top

    padded = cv2.copyMakeBorder(
        resized,
        pad_top,
        pad_bottom,
        pad_left,
        pad_right,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114),
    )
    return padded, scale, pad_left, pad_top


def _nms_per_class(
    boxes: np.ndarray,
    scores: np.ndarray,
    class_ids: np.ndarray,
    iou_threshold: float = 0.45,
    max_det: int = 300,
) -> List[int]:
    """Non-Maximum Suppression theo từng lớp bằng NumPy thuần (nhanh, chuẩn Ultralytics)."""
    selected: List[int] = []
    for cls in np.unique(class_ids):
        cls_indices = np.where(class_ids == cls)[0]
        cls_boxes = boxes[cls_indices]
        cls_scores = scores[cls_indices]
        order = np.argsort(cls_scores)[::-1]

        x1 = cls_boxes[:, 0]
        y1 = cls_boxes[:, 1]
        x2 = cls_boxes[:, 2]
        y2 = cls_boxes[:, 3]
        areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)

        while order.size > 0:
            i = int(order[0])
            selected.append(int(cls_indices[i]))
            if order.size == 1:
                break
            rest = order[1:]
            xx1 = np.maximum(x1[i], x1[rest])
            yy1 = np.maximum(y1[i], y1[rest])
            xx2 = np.minimum(x2[i], x2[rest])
            yy2 = np.minimum(y2[i], y2[rest])
            inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
            union = areas[i] + areas[rest] - inter + 1e-6
            iou = inter / union
            order = rest[iou <= iou_threshold]

    selected.sort(key=lambda idx: float(scores[idx]), reverse=True)
    return selected[:max_det]


def _draw_detections(bgr: np.ndarray, detections: List[DetectionItem]) -> np.ndarray:
    """Vẽ khung chữ nhật và nhãn độ tin cậy sắc nét trực tiếp bằng OpenCV (không cần tải font)."""
    annotated = bgr.copy()
    h, w = annotated.shape[:2]
    line_thickness = max(2, int(round(min(h, w) / 300.0)))
    font_scale = max(0.5, min(h, w) / 900.0)
    font_thickness = max(1, int(round(line_thickness * 0.75)))

    for det in detections:
        x1, y1, x2, y2 = [int(round(c)) for c in det.bbox]
        color = _PALETTE[det.class_id % len(_PALETTE)]
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, line_thickness)

        label = f"{det.class_name} {det.confidence:.2f}"
        (tw, th), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_thickness
        )
        pad = max(3, int(round(line_thickness * 1.5)))
        label_top = max(0, y1 - th - baseline - pad * 2)
        label_bottom = label_top + th + baseline + pad * 2
        label_right = min(w, x1 + tw + pad * 2)

        cv2.rectangle(annotated, (x1, label_top), (label_right, label_bottom), color, -1)
        cv2.putText(
            annotated,
            label,
            (x1 + pad, label_bottom - baseline - pad),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (255, 255, 255),
            font_thickness,
            cv2.LINE_AA,
        )

    return annotated


def _resolve_onnx_model_path(model_name: str) -> Optional[Path]:
    """Tìm file .onnx đã xuất sẵn tương ứng với YOLO_MODEL (VD: yolo11n.pt -> /app/yolo11n.onnx)."""
    raw_path = Path(model_name)
    candidates = [
        raw_path.with_suffix(".onnx"),
        Path.cwd() / raw_path.with_suffix(".onnx").name,
        BACKEND_DIR / raw_path.with_suffix(".onnx").name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def _load_onnx_class_names(onnx_path: Path, session: Any) -> Dict[int, str]:
    """Đọc bảng tên lớp COCO từ file JSON xuất kèm hoặc metadata nhúng sẵn trong file ONNX."""
    names_json = onnx_path.with_name(f"{onnx_path.stem}_names.json")
    if names_json.is_file():
        raw_map = json.loads(names_json.read_text(encoding="utf-8"))
        return {int(k): str(v) for k, v in raw_map.items()}

    meta_names = session.get_modelmeta().custom_metadata_map.get("names")
    if meta_names:
        parsed = ast.literal_eval(meta_names)
        if isinstance(parsed, dict):
            return {int(k): str(v) for k, v in parsed.items()}

    return {i: f"class_{i}" for i in range(80)}


class YoloDetector:
    """Quản lý mô hình YOLO nạp 1 lần khi khởi động; ưu tiên ONNX Runtime nếu sẵn có."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._lock = threading.Lock()
        self.engine = "ultralytics"
        self.model: Any = None
        self.ort_session: Any = None
        self.input_name: str = "images"
        self.input_size: int = 640
        self.class_names: Dict[int, str] = {}

        onnx_path = _resolve_onnx_model_path(model_name)
        if onnx_path is not None:
            try:
                import onnxruntime as ort

                print(f"[BOOT] Loading Ultralytics ONNX model '{onnx_path.name}' via ONNX Runtime...", flush=True)
                sess_options = ort.SessionOptions()
                sess_options.intra_op_num_threads = 1
                sess_options.inter_op_num_threads = 1
                sess_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                sess_options.enable_mem_pattern = True
                # Tắt arena giữ RAM vĩnh viễn để giữ RSS thấp ổn định dưới 512 MB trên Render Free
                sess_options.enable_cpu_mem_arena = False

                self.ort_session = ort.InferenceSession(
                    str(onnx_path),
                    sess_options=sess_options,
                    providers=["CPUExecutionProvider"],
                )
                inp = self.ort_session.get_inputs()[0]
                self.input_name = inp.name
                if len(inp.shape) >= 4 and isinstance(inp.shape[2], int):
                    self.input_size = int(inp.shape[2])
                self.class_names = _load_onnx_class_names(onnx_path, self.ort_session)
                self.engine = "onnxruntime"

                # Warmup 1 lượt để request đầu tiên của người dùng phản hồi nhanh ngay lập tức
                dummy = np.zeros((1, 3, self.input_size, self.input_size), dtype=np.float32)
                self.ort_session.run(None, {self.input_name: dummy})
                del dummy
                gc.collect()
                self.model_loaded = True
                print(
                    f"[BOOT] ONNX Runtime ready ({onnx_path.name}, imgsz={self.input_size}).",
                    flush=True,
                )
                return
            except ImportError:
                pass

        # Dự phòng: môi trường local có cài Ultralytics PyTorch (.pt)
        print(f"[BOOT] Loading Ultralytics PyTorch model '{model_name}'...", flush=True)
        import torch
        from ultralytics import YOLO

        torch.set_num_threads(1)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass

        self.model = YOLO(model_name)
        self.engine = "ultralytics"
        self.model_loaded = True
        gc.collect()
        print(f"[BOOT] Ultralytics model '{model_name}' loaded successfully.", flush=True)

    def _predict_bgr_onnx(
        self, bgr: np.ndarray, confidence: float
    ) -> Tuple[List[DetectionItem], Counter]:
        """Chạy suy luận 1 khung hình BGR bằng ONNX Runtime và giải mã tensor (1, 84, 8400)."""
        orig_h, orig_w = bgr.shape[:2]
        padded, scale, pad_left, pad_top = _letterbox(bgr, self.input_size)

        rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)
        blob = np.ascontiguousarray(rgb.transpose(2, 0, 1)[None, ...], dtype=np.float32)
        blob *= np.float32(1.0 / 255.0)

        raw = self.ort_session.run(None, {self.input_name: blob})[0]
        preds = raw[0].T if (raw.ndim == 3 and raw.shape[1] < raw.shape[2]) else raw[0]

        scores_matrix = preds[:, 4:]
        class_ids = np.argmax(scores_matrix, axis=1)
        confidences = scores_matrix[np.arange(scores_matrix.shape[0]), class_ids]

        mask = confidences >= confidence
        if not np.any(mask):
            return [], Counter()

        preds = preds[mask]
        class_ids = class_ids[mask]
        confidences = confidences[mask]

        cx, cy, bw, bh = preds[:, 0], preds[:, 1], preds[:, 2], preds[:, 3]
        x1 = np.clip((cx - bw * 0.5 - pad_left) / scale, 0.0, float(orig_w))
        y1 = np.clip((cy - bh * 0.5 - pad_top) / scale, 0.0, float(orig_h))
        x2 = np.clip((cx + bw * 0.5 - pad_left) / scale, 0.0, float(orig_w))
        y2 = np.clip((cy + bh * 0.5 - pad_top) / scale, 0.0, float(orig_h))
        boxes = np.stack([x1, y1, x2, y2], axis=1)

        keep_indices = _nms_per_class(boxes, confidences, class_ids, iou_threshold=0.45)

        detections: List[DetectionItem] = []
        counts: Counter = Counter()
        for idx in keep_indices:
            cls_id = int(class_ids[idx])
            cls_name = self.class_names.get(cls_id, f"class_{cls_id}")
            counts[cls_name] += 1
            detections.append(
                DetectionItem(
                    class_id=cls_id,
                    class_name=cls_name,
                    confidence=round(float(confidences[idx]), 4),
                    bbox=[round(float(c), 2) for c in boxes[idx].tolist()],
                )
            )

        return detections, counts

    def detect_image(
        self,
        image: Image.Image,
        confidence: float,
        output_path: Path,
    ) -> Dict[str, Any]:
        """Chạy YOLO trên ảnh RGB, vẽ khung kết quả và lưu xuống output_path."""
        start = time.perf_counter()
        width, height = image.size

        with self._lock:
            if self.engine == "onnxruntime":
                bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
                detections, counts_counter = self._predict_bgr_onnx(bgr, confidence)
                annotated_bgr = _draw_detections(bgr, detections)
                if output_path.suffix.lower() in (".jpg", ".jpeg"):
                    cv2.imwrite(str(output_path), annotated_bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
                else:
                    cv2.imwrite(str(output_path), annotated_bgr)
                del bgr, annotated_bgr
            else:
                results = self.model.predict(source=image, conf=confidence, verbose=False)
                result = results[0]

                detections = []
                counts_counter = Counter()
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
                detections.sort(key=lambda item: item.confidence, reverse=True)
                annotated_bgr = result.plot()
                cv2.imwrite(str(output_path), annotated_bgr)

        gc.collect()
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
        detect_stride: int = 1,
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
            stride = max(1, int(detect_stride))
            last_dets: List[DetectionItem] = []

            with self._lock:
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

                    run_inference = ((frames_processed - 1) % stride) == 0
                    if self.engine == "onnxruntime":
                        if run_inference:
                            last_dets, frame_counts = self._predict_bgr_onnx(frame, confidence)
                            for cls_name, cnt in frame_counts.items():
                                total_per_class[cls_name] += cnt
                                frames_present[cls_name] += 1
                                if cnt > max_per_frame[cls_name]:
                                    max_per_frame[cls_name] = cnt
                        annotated_frame = _draw_detections(frame, last_dets)
                    else:
                        if run_inference:
                            results = self.model.predict(source=frame, conf=confidence, verbose=False)
                            result = results[0]
                            frame_counts = Counter()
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
                        else:
                            annotated_frame = frame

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

            # Chuyển mã sang H.264 đơn luồng để trình duyệt phát mượt & không tràn RAM 512 MB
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
            gc.collect()
