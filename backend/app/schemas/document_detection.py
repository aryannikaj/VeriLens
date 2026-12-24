from typing import Literal
from pydantic import BaseModel, Field

from app.schemas.detection import DetectionResult
from app.schemas.text_detection import ChunkScore


class ImageScore(BaseModel):
    index: int
    page: int | None
    score: float = Field(ge=0, le=1)


class DocumentReport(DetectionResult):
    modality: Literal["document"] = "document"
    status: Literal["completed"] = "completed"
    classification: Literal["inconclusive"] = "inconclusive"
    model_score: None = None
    model_name: str = "VeriLens document analysis"
    model_version: str = "1"
    document_type: Literal["PDF", "DOCX"]
    page_count: int | None
    extracted_word_count: int
    analyzed_word_count: int
    ocr_pages: list[int]
    embedded_image_count: int
    analyzed_image_count: int
    image_scores: list[ImageScore]
    text_score: float | None
    chunks: list[ChunkScore]
    models: dict[str, str]
    partial: bool
