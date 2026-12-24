from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.detection import DetectionResult


class Frame(BaseModel):
    swap_score: float | None = Field(default=None, ge=0, le=1)
    timestamp_seconds: float
    score: float | None = Field(ge=0, le=1)


class VideoReport(DetectionResult):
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
