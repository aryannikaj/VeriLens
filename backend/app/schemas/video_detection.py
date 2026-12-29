from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.detection import DetectionResult


class VideoSignal(BaseModel):
    status: Literal["available", "no_faces", "unavailable", "partial"]
    model_name: str
    model_version: str
    analyzed_frames: int
    skipped_frames: int
    median_score: float | None = Field(ge=0, le=1)
    faces_analyzed: int | None = None


class Frame(BaseModel):
    general_score: float | None = Field(default=None, ge=0, le=1)
    facial_score: float | None = Field(default=None, ge=0, le=1)
    faces_analyzed: int = 0
    general_status: Literal["scored", "unavailable", "disabled"] = "disabled"
    facial_status: Literal["scored", "no_face", "unavailable", "disabled"] = "disabled"
    swap_score: float | None = Field(default=None, ge=0, le=1)
    timestamp_seconds: float
    score: float | None = Field(ge=0, le=1)


class VideoReport(DetectionResult):
    mode: Literal["general", "facial", "combined"] = "combined"
    general: VideoSignal | None
    facial: VideoSignal | None
    partial: bool
    aggregation: str = "Median of scored frames for each signal independently. Skipped frames are excluded."
    swap_score: float | None = Field(default=None, ge=0, le=1)
    modality: Literal["video"] = "video"
    status: Literal["completed"] = "completed"
    classification: Literal["inconclusive"] = "inconclusive"
    duration_seconds: float
    sampled_frames: int
    usable_frames: int
    skipped_frames: int
    aggregate_score: float | None
    frames: list[Frame]
    thresholds: dict[str, float | None]
