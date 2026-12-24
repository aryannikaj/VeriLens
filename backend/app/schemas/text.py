from typing import Literal
from app.schemas.common import ModelStatus
from pydantic import BaseModel, StrictStr


class TextInput(BaseModel):
    text: StrictStr


class TextReport(BaseModel):
    modality: Literal["text"] = "text"
    word_count: int
    character_count: int
    validation_status: Literal["passed"] = "passed"
    model_status: ModelStatus = "not_available"
