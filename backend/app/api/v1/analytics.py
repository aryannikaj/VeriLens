from typing import Annotated
from fastapi import APIRouter, Query, Request
from app.api.dependencies import Active, DB
from app.schemas.common import Response
from app.schemas.history import Dates, Period
from app.services import analytics_service as service
from app.utils.response_utils import success

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary")
def summary(request: Request, db: DB, user: Active, dates: Annotated[Dates, Query()]) -> Response[dict[str,int]]:
    return success(request, "Summary", service.summary(db, user.id, dates))


@router.get("/activity")
def activity(request: Request, db: DB, user: Active, dates: Annotated[Period, Query()]) -> Response[list[dict]]:
    return success(request, "UTC activity", service.activity(db, user.id, dates))


@router.get("/distribution")
def distribution(request: Request, db: DB, user: Active, dates: Annotated[Dates, Query()]) -> Response[dict[str,dict[str,int]]]:
    return success(request, "Distribution", service.distribution(db, user.id, dates))
