from fastapi import APIRouter, Request
from app.api.dependencies import DB
from app.database.health import ready
from app.detectors.registry import screenshot_module, document_module, text_module, audio_module, image_module, video_module
from app.core.exceptions import Problem
from app.schemas.error import Error

from app.core.config import settings
from app.schemas.common import Health, Info, Response
from app.utils.response_utils import success

router = APIRouter(tags=["System"])


@router.get("/health/ready", responses={503: {"model": Error}})
def readiness(request: Request, db: DB) -> Response[dict]:
    if not ready(db):
        raise Problem(503, "DATABASE_UNAVAILABLE", "Database unavailable.")
    return success(request, "Database connected", {
        "database_status": "connected", "image_models": image_module().modes, "video_components": video_module().modes,
        "audio_components": audio_module().modes, "text_components": text_module().modes,
        "document_components": document_module().modes,
        "screenshot_components": screenshot_module().modes})


def root(request: Request) -> Response[Info]:
    """Locate API documentation and health status."""
    return success(request, "API information", Info(
        application=settings.app_name, version=settings.app_version,
        health=settings.api_prefix + "/health"))


@router.get("/health")
def health(request: Request) -> Response[Health]:
    """Check the application without contacting external systems."""
    return success(request, f"{settings.app_name} is operational", Health(
        application=settings.app_name, version=settings.app_version, environment=settings.app_env))
