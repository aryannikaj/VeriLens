from typing import Literal
from uuid import UUID
from pydantic import BaseModel


class Error(BaseModel):
    success: Literal[False] = False
    request_id: UUID
    message: str
    error_code: str
    details: dict[str, object] = {}
