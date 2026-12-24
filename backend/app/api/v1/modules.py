from fastapi import APIRouter, Request
from app.detectors.registry import screenshot_module, document_module, text_module, audio_module, MODULES, image_module, video_module
from app.schemas.common import Module, Response
from app.utils.response_utils import success

router = APIRouter(tags=["Capabilities"])


@router.get("/detect/modules")
def modules(request: Request) -> Response[list[Module]]:
    """List supported inputs, configured limits and pending checks."""
    capabilities = {**MODULES, "image": image_module(), "video": video_module(), "audio": audio_module(), "text": text_module(), "document": document_module(),
                    "screenshot": screenshot_module()}
    return success(request, "Supported modules", list(capabilities.values()))
