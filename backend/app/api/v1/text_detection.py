from fastapi import APIRouter, Request

from app.api.dependencies import Active, DB
from app.schemas.common import Response
from app.schemas.text_detection import Submission, TextDetectionReport
from app.services.text_detection_service import analyze
from app.utils.response_utils import success

router = APIRouter(tags=["Text inference"])


@router.post("/detect/text")
def detect_text(request: Request, user: Active, db: DB,
                payload: Submission) -> Response[TextDetectionReport]:
    report = analyze(db, user.id, payload.text, request.state.request_id)
    return success(request, "Text analysis completed", report)
