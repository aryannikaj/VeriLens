from typing import Literal
from uuid import UUID, uuid4
from pydantic import BaseModel, Field
from app.schemas.common import ModelStatus


class FileReport(BaseModel):
    validation_id: UUID = Field(default_factory=uuid4)
    modality: str
    filename: str
    extension: str
    size_bytes: int
    declared_content_type: str | None
    identified_format: str
    sha256: str
    validation_status: Literal["partial"] = "partial"
    checks: dict[str, Literal["passed","pending"]]
    model_status: ModelStatus = "not_available"
    stored_permanently: Literal[False] = False
    configured_max_duration_seconds: int | None = None
    actual_duration_seconds: None = None
    duration_validation: Literal["pending"] | None = None
    configured_max_pages: int | None = None
    page_note: str | None = None
