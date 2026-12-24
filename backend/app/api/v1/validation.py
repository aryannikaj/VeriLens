from fastapi import APIRouter, Request, UploadFile

from app.detectors.registry import screenshot_module, document_module, text_module, audio_module, MODULES, image_module, video_module
from app.schemas.common import Module, Response
from app.schemas.text import TextInput, TextReport
from app.schemas.upload import FileReport
from app.services.file_service import validate_file
from app.services.validation_service import validate_text
from app.utils.response_utils import success

router = APIRouter(tags=["Preliminary validation"])


def register_file(module: Module) -> None:
    @router.post("/validate/" + module.id, name="Validate " + module.id)
    def validate(request: Request, file: UploadFile) -> Response[FileReport]:
        """Inspect one multipart file and discard it. No inference or safety guarantee."""
        report = validate_file(file, module, request.state.request_id)
        if module.id == "screenshot":
            report.model_status = screenshot_module().model_status
        if module.id == "document":
            report.model_status = document_module().model_status
        if module.id == "image":
            report.model_status = image_module().model_status
        if module.id == "audio":
            report.model_status = audio_module().model_status
        if module.id == "video":
            report.model_status = video_module().model_status
        return success(request, "Preliminary file validation completed", report)


for item in MODULES.values():
    if item.input_type == "file":
        register_file(item)


@router.post("/validate/text")
def text(request: Request, payload: TextInput) -> Response[TextReport]:
    """Check Unicode text limits and return counts only."""
    report = validate_text(payload.text)
    report.model_status = text_module().model_status
    return success(request, "Text validation completed", report)
