from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.api.dependencies import Active, DB
from app.core.exceptions import Problem
from app.schemas.common import Response
from app.schemas.image_detection import ImageReport
from app.services.image_detection_service import analyze
from app.utils.response_utils import success

router = APIRouter(tags=["Image inference"])
MODES = ["general", "general_review", "facial", "facial_crop", "portrait_256"]

# Parse the body only after the bearer dependency has authenticated the caller.
FORM = {"requestBody":{"required":True,"content":{"multipart/form-data":{"schema":{
    "type":"object", "required":["file"], "properties":{
        "file":{"type":"string","format":"binary"},
        "mode":{"type":"string","enum":MODES,"default":"general"}}}}}}}


@router.post("/detect/image", openapi_extra=FORM)
async def detect_image(request: Request, user: Active, db: DB) -> Response[ImageReport]:
    """Classify a complete image or the largest detected face using a local classifier."""
    async with request.form(max_files=1, max_fields=1, max_part_size=1024) as form:
        mode = form.get("mode", "general")
        file = form.get("file")
        if mode not in MODES or set(form) - {"mode","file"}:
            raise Problem(422, "INVALID_MODE", "Choose a supported image analysis mode.")
        if not isinstance(file, UploadFile):
            raise Problem(422, "MISSING_IMAGE", "Select an image.")
        cropped = mode == "facial_crop"
        spectrum = mode == "portrait_256"
        review = mode == "general_review"
        report = await run_in_threadpool(analyze, db, user.id, file,
                                         "general" if spectrum or review else "facial" if cropped else mode,
                                         request.state.request_id, cropped=cropped, spectrum=spectrum,
                                         review=review)
        return success(request, "Image analysis completed", report)
