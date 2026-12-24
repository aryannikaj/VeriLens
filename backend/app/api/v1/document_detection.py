from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.api.dependencies import Active, DB
from app.core.exceptions import Problem
from app.schemas.common import Response
from app.schemas.document_detection import DocumentReport
from app.services.document_detection_service import analyze
from app.utils.response_utils import success

router = APIRouter(tags=["Document inference"])
FORM = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}
}}}}}


@router.post("/detect/document", openapi_extra=FORM)
async def detect_document(request: Request, user: Active, db: DB) -> Response[DocumentReport]:
    async with request.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise Problem(422, "MISSING_DOCUMENT", "Select a PDF or DOCX file.")
        report = await run_in_threadpool(analyze, db, user.id, file, request.state.request_id)
        return success(request, "Document analysis completed", report)
