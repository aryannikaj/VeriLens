from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.api.dependencies import Active, DB
from app.core.exceptions import Problem
from app.schemas.common import Response
from app.schemas.audio_detection import AudioReport
from app.services.audio_detection_service import analyze
from app.utils.response_utils import success

router = APIRouter(tags=["Audio inference"])
FORM = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}
}}}}}


@router.post("/detect/audio", openapi_extra=FORM)
async def detect_audio(request: Request, user: Active, db: DB) -> Response[AudioReport]:
    async with request.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise Problem(422, "MISSING_AUDIO", "Select a WAV, MP3 or FLAC recording.")
        report = await run_in_threadpool(analyze, db, user.id, file, request.state.request_id)
        return success(request, "Audio analysis completed", report)
