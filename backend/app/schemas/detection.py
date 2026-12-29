from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, NonNegativeFloat, PositiveInt


class Finding(BaseModel):
    finding_type: str
    description: str
    severity: str
    timestamp: NonNegativeFloat | None = None
    page_number: PositiveInt | None = None
    bounding_box: tuple[float,float,float,float] | None = None


class DetectionResult(BaseModel):
    analysis_id: UUID
    modality: str
    classification: Literal["synthetic", "authentic", "ai_generated", "human_written", "likely_authentic", "likely_ai_generated",
                            "potentially_manipulated", "inconclusive", "analysis_failed"]
    model_score: float | None = None
    score_type: str | None = None
    model_name: str
    model_version: str
    processing_time_ms: NonNegativeFloat
    findings: list[Finding] = []
    warnings: list[str] = []
    limitations: list[str] = []
    created_at: datetime
