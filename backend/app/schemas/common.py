from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel

T = TypeVar("T")


class Response(BaseModel, Generic[T]):
    request_id: UUID
    success: Literal[True] = True
    message: str
    data: T


class Info(BaseModel):
    application: str
    version: str
    docs: str = "/docs"
    redoc: str = "/redoc"
    openapi: str = "/openapi.json"
    health: str


class Health(BaseModel):
    application: str
    version: str
    environment: str
    status: Literal["healthy"] = "healthy"
    database_status: Literal["not_checked"] = "not_checked"
    model_status: Literal["not_checked"] = "not_checked"


ModelStatus = Literal["not_available", "available", "partial", "not_loaded",
                      "unavailable", "loading", "not_downloaded"]


class Module(BaseModel):
    id: str
    name: str
    description: str
    input_type: Literal["file","text"]
    supported_formats: list[str]
    max_size_mb: int | None = None
    max_duration_seconds: int | None = None
    max_pages: int | None = None
    max_words: int | None = None
    max_characters: int | None = None
    model_status: ModelStatus = "not_available"
    modes: dict[str,str] | None = None
    validation_status: Literal["partial","available"]
    pending_checks: list[str]
