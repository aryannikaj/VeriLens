from typing import Literal
from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.api.dependencies import Active, DB
from app.core.exceptions import Problem
from app.schemas.common import Response
from app.schemas.video_detection import VideoReport
from app.services.video_detection_service import analyze
from app.utils.response_utils import success

router = APIRouter(tags=["Video inference"])
FORM = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}
}}}}}


@router.post("/detect/video", openapi_extra=FORM)
async def detect_video(request: Request, user: Active, db: DB, mode: Literal["general", "facial", "combined"] = "combined") -> Response[VideoReport]:
    async with request.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise Problem(422, "MISSING_VIDEO", "Select an MP4 or WebM video.")
        report = await run_in_threadpool(analyze, db, user.id, file, request.state.request_id, mode)
        return success(request, "Video analysis completed", report)
