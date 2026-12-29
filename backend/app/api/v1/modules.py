from fastapi import APIRouter, Request
from app.detectors.registry import text_module, image_module, video_module
from app.schemas.common import Module, Response
from app.utils.response_utils import success

router = APIRouter(tags=["Capabilities"])


@router.get("/detect/modules")
def modules(request: Request) -> Response[list[Module]]:
    """List supported inputs, configured limits and pending checks."""
    capabilities = {"image": image_module(), "video": video_module(), "text": text_module()}
    return success(request, "Supported modules", list(capabilities.values()))
