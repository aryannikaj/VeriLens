from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.schemas.detection import DetectionResult
from app.schemas.text import TextInput


class Submission(TextInput):
    model_config = ConfigDict(extra="forbid")


class ChunkScore(BaseModel):
    token_count: PositiveInt
    score: float = Field(ge=0, le=1)


class TextDetectionReport(DetectionResult):
    modality: Literal["text"] = "text"
    status: Literal["completed"] = "completed"
    classification: Literal["ai_generated", "human_written", "inconclusive"] = "inconclusive"
    word_count: int
    character_count: int
    chunk_count: int
    chunks: list[ChunkScore]
    aggregate_score: float | None
    reason: str | None = None
