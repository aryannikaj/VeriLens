from app.core.config import settings
from app.schemas.common import Module
from app.detectors.image.model_loader import status


def text_module():
    from app.detectors.text.model import status as text_status
    from importlib.util import find_spec

    state = text_status()
    language = "ready" if find_spec("langdetect") else "unavailable"
    overall = "available" if state == "ready" else state
    return MODULES["text"].model_copy(update={
        "modes": {"modernbert": state, "language": language},
        "model_status": overall if language == "ready" else "unavailable",
        "description": "Experimental English ModernBERT text detector.",
    })


def video_module():
    from app.preprocessing.video import executable
    from app.core.exceptions import Problem
    from app.detectors.image.face_locator import video_locator

    modes = {"general": status("general"), "facial": status("facial")}
    for name in ("ffmpeg", "ffprobe"):
        try:
            executable(name)
            modes[name] = "ready"
        except Problem:
            modes[name] = "unavailable"
    try:
        video_locator()
        modes["locator"] = "ready"
    except Exception:
        modes["locator"] = "unavailable"
    state = modes["general"]
    if state in ("unavailable", "not_downloaded") and modes["locator"] == "ready":
        state = modes["facial"]
    if "unavailable" in (modes["ffmpeg"], modes["ffprobe"]):
        state = "unavailable"
    return MODULES["video"].model_copy(update={
        "modes": modes, "model_status": "available" if state == "ready" else state,
        "description": "Sample full frames with optional largest-face analysis. Video classification is inconclusive.",
        "validation_status": "available" if modes["ffmpeg"] == modes["ffprobe"] == "ready" else "partial",
        "pending_checks": [] if modes["ffmpeg"] == modes["ffprobe"] == "ready" else MODULES["video"].pending_checks,
    })


def image_module():
    modes = {key: status(key) for key in ("general", "facial")}
    states = set(modes.values())
    overall = ("available" if states == {"ready"} else "partial" if len(states)>1
               else next(iter(states)))
    return MODULES["image"].model_copy(update={
        "modes": modes, "model_status": overall, "validation_status": "available",
        "pending_checks": [], "description": "Full image or largest detected face"
    })


def module(key: str, description: str, formats: str, pending: str) -> Module:
    text = key == "text"
    return Module(
        id=key, name=f"{key.title()} Detection", description=description,
        input_type="text" if text else "file", supported_formats=formats.split(),
        max_size_mb=getattr(settings, f"max_{key}_size_mb") if not text else None,
        max_duration_seconds=getattr(settings, f"max_{key}_duration_seconds", None),
        max_words=settings.max_text_words if text else None,
        max_characters=settings.max_text_characters if text else None,
        validation_status="available" if text else "partial",
        pending_checks=pending.split(),
    )


MODULES = {item.id: item for item in (
    module("image", "Synthetic or edited photos", "jpg jpeg png webp", "full_image_decoding"),
    module("video", "Manipulated video", "mp4 webm", "video_duration media_decoding"),
    module("text", "Generated writing", "text", ""),
)}
