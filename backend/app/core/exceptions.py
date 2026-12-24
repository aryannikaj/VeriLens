from http import HTTPStatus
from sqlalchemy.exc import SQLAlchemyError, OperationalError, InterfaceError, TimeoutError

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.schemas.error import Error


class Problem(Exception):
    def __init__(self, status: int, code: str, message: str, **details: object):
        super().__init__(message)
        self.status = status
        self.code = code
        self.details = details


def failure(request: Request, exc: Problem) -> JSONResponse:
    body = Error(request_id=request.state.request_id, message=str(exc),
                 error_code=exc.code, details=exc.details)
    headers = {"WWW-Authenticate":"Bearer"} if exc.status == 401 else {}
    return JSONResponse(body.model_dump(mode="json"), status_code=exc.status, headers=headers)


async def handle_error(request: Request, exc: Exception) -> JSONResponse:
    if isinstance(exc, (OperationalError, InterfaceError, TimeoutError)):
        return failure(request, Problem(503, "DATABASE_UNAVAILABLE", "Database unavailable."))
    if isinstance(exc, SQLAlchemyError):
        return failure(request, Problem(500, "DATABASE_ERROR", "Database operation failed."))
    if isinstance(exc, Problem):
        return failure(request, exc)
    if isinstance(exc, RequestValidationError):
        if any(item["type"] == "json_invalid" for item in exc.errors()):
            return failure(request, Problem(400, "INVALID_JSON", "Malformed JSON body."))
        return failure(request, Problem(422, "INVALID_REQUEST", "Check the required fields and input types."))
    if isinstance(exc, HTTPException):
        status = exc.status_code
        code = "BODY_TOO_LARGE" if status == 413 else f"HTTP_{status}"
        return failure(request, Problem(status, code, HTTPStatus(status).phrase))
    return failure(request, Problem(500, "INTERNAL_ERROR", "Unable to process the request."))
