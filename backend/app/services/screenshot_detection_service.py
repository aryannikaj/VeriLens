from time import perf_counter

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.detectors.image import detector, model_loader
from app.detectors.registry import MODULES
from app.detectors.text import model
from app.preprocessing.image_preprocessing import decode
from app.preprocessing.screenshot import recognize, verified_ocr
from app.schemas.screenshot_detection import ScreenshotReport
from app.schemas.text_detection import ChunkScore
from app.services import analysis_service as store
from app.services.file_service import validate_file
from app.services.image_detection_service import slots
from app.services.text_detection_service import aggregate, exclusion
from app.services.validation_service import validate_text

LIMITS = [
    "Screenshots can be edited. Automated analysis cannot establish the truth of a payment, conversation or transaction.",
    "The image score measures whole-image synthetic patterns. It cannot locate edits or prove manipulation from fonts or layout.",
    "English OCR may miss or misread text. The text model was trained on GPT-2 output and may misclassify short or unfamiliar writing.",
    "Both model scores are uncalibrated. Neither measures screenshot authenticity.",
]


def inspect(image):
    warnings, models = [], {}
    image_score = text_score = None
    image_state, text_state = model_loader.status("general"), model.status()
    if image_state in ("not_loaded", "ready"):
        try:
            bundle = model_loader.load("general")
            image_score = detector.predict(image, "general", bundle)["synthetic_score"]
            spec = model_loader.SPECS["general"]
            models["image"] = spec["id"] + " @ " + spec["revision"]
            image_state = "ready"
        except Exception:
            image_state = "failed"
    if image_score is None:
        warnings.append("Whole-image scoring unavailable. Check the local general image model.")

    command = verified_ocr()
    status = "unavailable"
    text = None
    if command:
        try:
            text = recognize(image, command)
            status = "completed" if text else "no_text"
        except Exception:
            status = "failed"
            warnings.append("OCR failed or timed out. Text scoring was skipped.")
    else:
        warnings.append("OCR unavailable. Check Tesseract, English data and pytesseract. Text scoring was skipped.")

    words = len(text.split()) if text is not None else None
    if status == "no_text":
        warnings.append("OCR found no readable text. Text scoring was skipped.")
    elif text:
        if words > settings.max_text_words or len(text) > settings.max_text_characters:
            warnings.append("OCR output exceeds the text detector limits. Text scoring was skipped.")
        elif text_state not in ("not_loaded", "ready"):
            warnings.append("Text scoring unavailable. Check the local text model.")
        else:
            try:
                validate_text(text)
                reason = exclusion(text)
                if reason:
                    warnings.append("Text scoring skipped. " + reason)
                else:
                    bundle = model.load()
                    chunks = [ChunkScore(token_count=n, score=s) for n, s in model.predict(text, bundle)]
                    text_score = aggregate(chunks)
                    text_state = "ready"
                    models["text"] = model.SPEC["id"] + " @ " + model.SPEC["revision"]
            except Exception:
                text_state = "failed"
                warnings.append("Text scoring failed. Check the local language and text components.")
    # Neither OCR text nor model input tokens cross this boundary.
    return dict(image_score=image_score, text_score=text_score, models=models,
                image_model_status=image_state, text_model_status=text_state,
                ocr_available=bool(command), ocr_status=status, extracted_word_count=words,
                extracted_character_count=len(text) if text is not None else None,
                warnings=warnings, partial=bool(warnings))


def analyze(db, owner, file, request_id):
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Detector busy. Please retry shortly.")
    key = None
    started = perf_counter()
    try:
        upload = validate_file(file, MODULES["screenshot"], request_id)
        file.file.seek(0)
        image, info = decode(file.file, upload.size_bytes, upload.extension)
        with image:
            row = store.create_analysis_record(db, owner, "screenshot", upload.filename,
                                               upload.size_bytes, info["format"])
            store.update_analysis_status(db, owner, row.id, "processing")
            pending, created = row.id, row.created_at
            db.commit()
            key = pending
            output = inspect(image)
        report = ScreenshotReport(
            analysis_id=key, created_at=created, width=info["width"], height=info["height"],
            format=info["format"], **output, limitations=LIMITS,
            processing_time_ms=round((perf_counter()-started)*1000, 3))
        store.save_analysis_result(db, owner, report)
        row.attributes = report.model_dump(mode="json")
        db.commit()
        return report
    except Exception as error:
        if key is not None:
            db.rollback()
            store.mark_analysis_failed(db, owner, key)
            row.attributes = {"reason": "Screenshot processing failed."}
            db.commit()
        if isinstance(error, (Problem, SQLAlchemyError)):
            raise
        logger.error("%s screenshot processing failed (%s)", request_id, type(error).__name__)
        raise Problem(503, "SCREENSHOT_FAILED", "Screenshot processing failed. Please retry.") from None
    finally:
        slots.release()
