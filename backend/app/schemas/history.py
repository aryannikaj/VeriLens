from datetime import date, datetime, UTC, timedelta
from typing import Literal, Self
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

Modality = Literal["image","video","text"]
Label = Literal["synthetic", "authentic", "ai_generated", "human_written", "likely_authentic","likely_ai_generated","potentially_manipulated","inconclusive","analysis_failed"]


class Dates(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end_date == date.max or (self.start_date and self.end_date and self.start_date > self.end_date):
            raise ValueError("Invalid date range")
        return self


class Period(Dates):
    @model_validator(mode="after")
    def limited(self) -> Self:
        self.end_date = self.end_date or datetime.now(UTC).date()
        if self.end_date.year < 2:
            raise ValueError("Invalid end date")
        self.start_date = self.start_date or self.end_date - timedelta(days=29)
        if not 0 <= (self.end_date - self.start_date).days < 366:
            raise ValueError("Choose up to 366 days")
        return self


class Filters(Dates):
    modality: Modality | None = None
    classification: Label | None = None
    search: str | None = Field(None, max_length=255, pattern=r"^[^\x00]*$")
    page: int = Field(1, ge=1, le=10000000)
    page_size: int = Field(20, ge=1, le=100)


class Item(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    modality: Modality
    original_filename: str | None
    status: str
    classification: Label | None
    created_at: datetime


class Finding(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    finding_type: str
    description: str
    severity: Literal["info","low","medium","high"]
    evidence: dict | None = None


class Detail(Item):
    file_size_bytes: int | None
    file_format: str | None
    model_name: str | None
    model_version: str | None
    model_score: float | None
    score_type: str | None
    processing_time_ms: float | None
    metadata: dict | None = Field(validation_alias="attributes")
    findings: list[Finding]


class Page(BaseModel):
    items: list[Item]
    total: int
    page: int
    page_size: int
    total_pages: int
