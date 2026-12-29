from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.detection import DetectionResult

Mode = Literal["general", "facial"]


class ImageInfo(BaseModel):
    width: int
    height: int
    format: str
    color_mode: str
    size_bytes: int
    exif_present: bool


class ModelInfo(BaseModel):
    name: str
    revision: str
    architecture: str = "Vision Transformer (ViT-B/16)"
    device: str


class Thresholds(BaseModel):
    low: float
    high: float
    validation_status: Literal["preliminary"] = "preliminary"


class ImageReport(DetectionResult):
    modality: Literal["image"] = "image"
    status: Literal["completed"] = "completed"
    mode: Mode
    model: ModelInfo
    image_info: ImageInfo
    thresholds: Thresholds
    synthetic_score: float | None = Field(ge=0, le=1)
    review_score: float | None = Field(default=None, ge=0, le=1)
    other_class_score: float | None = Field(ge=0, le=1)
    raw_model_label: str | None
    region: Literal["full_image","largest_face","none"]
    faces_detected: int | None
    faces_analyzed: int
    selected_face_bounding_box: tuple[int,int,int,int] | None
    inference_time_ms: float | None
