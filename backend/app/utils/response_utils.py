from typing import TypeVar
from fastapi import Request
from app.schemas.common import Response

T = TypeVar("T")


def success(request: Request, message: str, data: T) -> Response[T]:
    return Response(request_id=request.state.request_id, message=message, data=data)
