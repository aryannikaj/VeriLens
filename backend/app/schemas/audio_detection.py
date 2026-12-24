from typing import Literal
from pydantic import Field
from app.schemas.detection import DetectionResult


class AudioReport(DetectionResult):
    modality: Literal["audio"] = "audio"
    status: Literal["completed"] = "completed"
    classification: Literal["inconclusive"] = "inconclusive"
    model_score: float = Field(ge=0, le=1)
    conversion_score: float | None = Field(default=None, ge=0, le=1)
    conversion_revision: str | None = None
    score_type: Literal["uncalibrated_synthetic_speech_score"] = "uncalibrated_synthetic_speech_score"
    duration_seconds: float
    sample_rate: int
    segments_analyzed: int
    segments_skipped: int
