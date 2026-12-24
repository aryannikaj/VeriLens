from uuid import UUID
from typing import Annotated
from fastapi import APIRouter, Query, Request
from app.api.dependencies import Active, DB
from app.schemas.common import Response
from app.schemas.history import Filters, Detail, Page
from app.services import analysis_service as service
from app.utils.response_utils import success

router = APIRouter(prefix="/history", tags=["History"])


@router.get("")
def history(request: Request, db: DB, user: Active, filters: Annotated[Filters, Query()]) -> Response[Page]:
    return success(request, "Analysis history", service.history(db, user.id, filters))


@router.get("/{analysis_id}")
def detail(request: Request, db: DB, user: Active, analysis_id: UUID) -> Response[Detail]:
    return success(request, "Analysis details", service.detail(db, user.id, analysis_id))


@router.delete("/{analysis_id}")
def delete(request: Request, db: DB, user: Active, analysis_id: UUID) -> Response[dict]:
    service.delete(db, user.id, analysis_id)
    return success(request, "Analysis deleted", {"deleted": True})
