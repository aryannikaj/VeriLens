from fastapi import APIRouter

from app.schemas.error import Error
from app.services.detection_service import require_detector

router = APIRouter(tags=["Detection availability"])


@router.post("/detect/{modality}", status_code=501, response_model=Error)
def detect(modality: str) -> None:
    """Report unavailable engines without receiving or parsing a file."""
    require_detector(modality)
