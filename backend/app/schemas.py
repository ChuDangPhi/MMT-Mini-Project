"""Định nghĩa khuôn dữ liệu JSON (Pydantic Schemas) cho các API endpoint."""

from typing import Dict, List

from pydantic import BaseModel, Field


class LimitsInfo(BaseModel):
    max_image_size_mb: int
    max_video_size_mb: int
    max_video_duration_sec: int
    max_video_dimension: int


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["ok"])
    model_name: str
    model_loaded: bool
    cors_enabled: bool
    allowed_origins: List[str]
    limits: LimitsInfo


class DetectionItem(BaseModel):
    class_id: int
    class_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    bbox: List[float] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Tọa độ khung hình chữ nhật [x1, y1, x2, y2] theo pixel",
    )


class ImageDetectResponse(BaseModel):
    filename: str
    width: int
    height: int
    confidence_threshold: float
    total_objects: int
    counts: Dict[str, int]
    detections: List[DetectionItem]
    processing_time_ms: float
    result_filename: str
    result_url: str


class VideoClassSummary(BaseModel):
    class_name: str
    total_detections: int = Field(
        ..., description="Tổng số lượt xuất hiện của lớp này trên tất cả khung hình"
    )
    max_per_frame: int = Field(
        ..., description="Số lượng tối đa cùng xuất hiện trong một khung hình"
    )
    frames_present: int = Field(
        ..., description="Số khung hình có chứa đối tượng thuộc lớp này"
    )


class VideoDetectResponse(BaseModel):
    filename: str
    width: int
    height: int
    fps: float
    duration_sec: float
    frames_processed: int
    confidence_threshold: float
    total_detections: int
    counts: Dict[str, int]
    summary: List[VideoClassSummary]
    processing_time_ms: float
    result_filename: str
    result_url: str
