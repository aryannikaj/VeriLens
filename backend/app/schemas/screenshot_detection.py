from typing import Literal
from pydantic import Field

from app.schemas.detection import DetectionResult


class ScreenshotReport(DetectionResult):
    modality: Literal["screenshot"] = "screenshot"
    status: Literal["completed"] = "completed"
    classification: Literal["inconclusive"] = "inconclusive"
    model_score: None = None
    model_name: str = "VeriLens screenshot analysis"
    model_version: str = "1"
    width: int
    height: int
    format: str
    ocr_available: bool
    ocr_status: Literal["completed", "no_text", "unavailable", "failed"]
    extracted_character_count: int | None
    extracted_word_count: int | None
    image_score: float | None = Field(ge=0, le=1)
    text_score: float | None = Field(ge=0, le=1)
    image_model_status: str
    text_model_status: str
    models: dict[str, str]
    partial: bool
