from app.core.config import settings
from app.schemas.common import Module
from app.detectors.image.model_loader import status


def screenshot_module():
    """Report OCR, language and lazy model readiness independently."""
    from app.preprocessing.screenshot import verified_ocr

    text_modes = text_module().modes
    modes = {"image": status("general"), "ocr": "ready" if verified_ocr() else "unavailable",
             "text": text_modes["roberta"], "language": text_modes["language"]}
    if all(v == "ready" for v in modes.values()):
        state = "available"
    elif "not_loaded" in modes.values() and all(v in ("ready", "not_loaded") for v in modes.values()):
        state = "not_loaded"
    else:
        state = "partial"
    return MODULES["screenshot"].model_copy(update={
        "modes": modes, "model_status": state, "validation_status": "available", "pending_checks": [],
        "description": "Separate whole-image and English OCR text scores. Cannot verify depicted events.",
    })


def document_module():
    from importlib.util import find_spec
    from app.preprocessing.document import ocr_command

    modes = {key: "ready" if find_spec(name) else "unavailable"
             for key, name in (("pdf", "pymupdf"), ("docx", "docx"), ("xml", "defusedxml"))}
    modes["ocr"] = "ready" if ocr_command() else "unavailable"
    text_modes = text_module().modes
    modes["text"] = text_modes["roberta"]
    modes["language"] = text_modes["language"]
    modes["image"] = status("general")
    state = "available" if all(v == "ready" for v in modes.values()) else "partial"
    if modes["pdf"] == "unavailable" and "unavailable" in (modes["docx"], modes["xml"]):
        state = "unavailable"
    return MODULES["document"].model_copy(update={
        "modes": modes, "model_status": state,
        "description": "PDF and DOCX metadata, text and embedded image analysis. Page limit applies to PDF only.",
        "validation_status": "available" if all(modes[k] == "ready" for k in ("pdf","docx","xml")) else "partial",
        "pending_checks": [] if state != "unavailable" else ["content_extraction"],
    })


def text_module():
    from app.detectors.text.model import status as text_status
    from importlib.util import find_spec

    state = text_status()
    language = "ready" if find_spec("langdetect") else "unavailable"
    overall = "available" if state == "ready" else state
    return MODULES["text"].model_copy(update={
        "modes": {"roberta": state, "language": language},
        "model_status": overall if language == "ready" else "unavailable",
        "description": "Experimental English GPT-2 output detector.",
    })


def audio_module():
    from app.core.exceptions import Problem
    from app.preprocessing.media import executable
    from app.detectors.audio.model import status as speech_status

    modes = {"speech": speech_status()}
    for name in ("ffmpeg", "ffprobe"):
        try:
            executable(name, "audio")
            modes[name] = "ready"
        except Problem:
            modes[name] = "unavailable"
    tools_ready = modes["ffmpeg"] == modes["ffprobe"] == "ready"
    state = modes["speech"] if tools_ready else "unavailable"
    return MODULES["audio"].model_copy(update={
        "modes": modes, "model_status": "available" if state == "ready" else state,
        "description": "Synthetic speech scoring. Classification is inconclusive.",
        "validation_status": "available" if tools_ready else "partial",
        "pending_checks": [] if tools_ready else MODULES["audio"].pending_checks,
    })


def video_module():
    from app.preprocessing.video import executable
    from app.core.exceptions import Problem
    from app.detectors.image.face_locator import cascade

    modes = {"facial": status("facial")}
    for name in ("ffmpeg", "ffprobe"):
        try:
            executable(name)
            modes[name] = "ready"
        except Problem:
            modes[name] = "unavailable"
    try:
        cascade()
        modes["locator"] = "ready"
    except Exception:
        modes["locator"] = "unavailable"
    state = "unavailable" if "unavailable" in modes.values() else modes["facial"]
    return MODULES["video"].model_copy(update={
        "modes": modes, "model_status": "available" if state == "ready" else state,
        "description": "Sampled facial scores only. Video classification is inconclusive.",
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
        max_pages=settings.max_document_pages if key == "document" else None,
        max_words=settings.max_text_words if text else None,
        max_characters=settings.max_text_characters if text else None,
        validation_status="available" if text else "partial",
        pending_checks=pending.split(),
    )


MODULES = {item.id: item for item in (
    module("image", "Synthetic or edited photos", "jpg jpeg png webp", "full_image_decoding"),
    module("video", "Manipulated video", "mp4 webm", "video_duration media_decoding"),
    module("audio", "Synthetic speech", "wav mp3 flac", "audio_duration media_decoding"),
    module("text", "Generated writing", "text", ""),
    module("document", "Altered documents", "pdf docx", "page_count content_extraction"),
    module("screenshot", "Screenshot analysis", "jpg jpeg png webp", "full_image_decoding"),
)}
