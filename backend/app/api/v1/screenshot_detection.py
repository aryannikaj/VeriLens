from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.api.dependencies import Active, DB
from app.core.exceptions import Problem
from app.schemas.common import Response
from app.schemas.screenshot_detection import ScreenshotReport
from app.services.screenshot_detection_service import analyze
from app.utils.response_utils import success

router = APIRouter(tags=["Screenshot inference"])
FORM = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}
}}}}}


@router.post("/detect/screenshot", openapi_extra=FORM)
async def detect_screenshot(request: Request, user: Active, db: DB) -> Response[ScreenshotReport]:
    async with request.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise Problem(422, "MISSING_SCREENSHOT", "Select a JPG, JPEG, PNG or WEBP screenshot.")
        report = await run_in_threadpool(analyze, db, user.id, file, request.state.request_id)
        return success(request, "Screenshot analysis completed", report)
