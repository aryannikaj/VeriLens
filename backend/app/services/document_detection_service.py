from datetime import datetime
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic

from PIL import Image
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.detectors.image import detector, model_loader
from app.detectors.registry import MODULES
from app.detectors.text import model
from app.preprocessing.document import extract
from app.schemas.detection import Finding
from app.schemas.document_detection import DocumentReport, ImageScore
from app.schemas.text_detection import ChunkScore
from app.services import analysis_service as store
from app.services.file_service import validated_path
from app.services.image_detection_service import slots
from app.services.text_detection_service import exclusion, aggregate
from app.services.validation_service import validate_text

LIMITS = [
    "This analysis cannot prove authenticity, verify signatures or establish forgery.",
    "Metadata can be edited or removed. Missing fields and editing software are informational.",
    "Text and image scores are independent, uncalibrated model outputs. Neither establishes authorship.",
    "English OCR may misread scans. GPT-2 detection can miss new generators and misclassify human writing.",
    "Only body text and supported embedded raster images are examined. Layout, inline graphics and hidden content may be missed.",
]


def timestamp(raw):
    if not raw:
        return None
    try:
        if raw.startswith("D:"):
            stamp = raw[2:].replace("'", "")
            if not re.fullmatch(r"\d{14}(?:Z|[+-]\d{4})?", stamp):
                return None
            return datetime.strptime(stamp, "%Y%m%d%H%M%S" + ("%z" if len(stamp) > 14 else ""))
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def findings(meta, issues):
    items = []

    def add(kind, description, severity="info"):
        items.append(Finding(finding_type=kind, description=description, severity=severity))

    for key, label in (("author", "Author"), ("editor", "Last editor")):
        add("metadata", f"{label} field " + ("present." if meta.get(key, "").strip() else "absent."))
    for key, label in (("producer", "Producer"), ("creator", "Creating application")):
        value = " ".join(meta.get(key, "").split())[:80]
        if value or key == "producer":
            add("metadata", f"{label} · {value or 'not supplied'}")
    created, modified = (timestamp(meta.get(key)) for key in ("creationDate", "modDate"))
    for label, date, key in (("Created", created, "creationDate"), ("Modified", modified, "modDate")):
        value = date.isoformat() if date else "incomplete or unrecognized" if meta.get(key) else "not supplied"
        add("metadata", f"{label} · {value}")
    if created and modified:
        if (created.tzinfo is None) != (modified.tzinfo is None):
            add("metadata", "Date ordering not compared because time zone information differs.")
        elif modified < created:
            add("date_order", "Recorded modification precedes creation. Check the source dates and clock settings.", "low")
    for issue in issues:
        add("structure", issue, "low")
    return items


def score(data, folder, deadline):
    warnings = data["warnings"]
    text = data.pop("text")
    words = len(text.split())
    if words > settings.max_text_words:
        end = next(m.start() for i, m in enumerate(re.finditer(r"\S+", text)) if i == settings.max_text_words)
        text = text[:end]
        warnings.append(f"Text inference limited to {settings.max_text_words:,} words.")
    chunks, images, models = [], [], {}
    try:
        reason = exclusion(text) if text.strip() else "No readable text extracted."
    except ImportError:
        reason = "Language identification is unavailable."
    if reason:
        warnings.append("Text scoring skipped. " + reason)
    elif monotonic() < deadline:
        validate_text(text)
        try:
            bundle = model.load()
            for n, value in model.predict(text, bundle):
                chunks.append(ChunkScore(token_count=n, score=value))
                if monotonic() >= deadline:
                    chunks.clear()
                    warnings.append("Text scoring exceeded the time budget. No partial score reported.")
                    break
            if chunks:
                models["text"] = model.SPEC["id"] + " @ " + model.SPEC["revision"]
        except Exception as exc:
            logger.warning("Document text scoring unavailable (%s)", type(exc).__name__)
            chunks.clear()
            warnings.append("Text model unavailable or inference failed.")
    else:
        warnings.append("Text scoring skipped due to the time budget.")
    for i, page in enumerate(data["images"]):
        if monotonic() >= deadline:
            warnings.append("Remaining images skipped due to the time budget.")
            break
        try:
            with Image.open(folder / f"image{i}.png") as image:
                result = detector.predict(image, "general", model_loader.load("general"))
            images.append(ImageScore(index=i + 1, page=page, score=result["synthetic_score"]))
            spec = model_loader.SPECS["general"]
            models["image"] = spec["id"] + " @ " + spec["revision"]
        except Exception as exc:
            logger.warning("Document image scoring unavailable (%s)", type(exc).__name__)
            warnings.append("Image inference failed or model unavailable. Remaining images skipped.")
            break
    return dict(extracted_word_count=words, analyzed_word_count=len(text.split()) if chunks else 0,
                text_score=aggregate(chunks), chunks=chunks, image_scores=images, models=models,
                analyzed_image_count=len(images), embedded_image_count=data["candidates"])


def analyze(db, owner, file, request_id):
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Detector busy. Please retry shortly.")
    started = monotonic()
    key = None
    try:
        with TemporaryDirectory(dir=settings.upload_directory) as directory:
            folder = Path(directory)
            with validated_path(file, MODULES["document"], request_id) as (upload, path):
                data = extract(path, folder, started + 55)
            row = store.create_analysis_record(db, owner, "document", upload.filename,
                                               upload.size_bytes, upload.extension)
            store.update_analysis_status(db, owner, row.id, "processing")
            pending, created = row.id, row.created_at
            db.commit()
            key = pending
            scores = score(data, folder, started + 100)

        report = DocumentReport(
            analysis_id=key, created_at=created, document_type=upload.extension.upper(),
            page_count=data["pages"], ocr_pages=data["ocr_pages"], **scores,
            findings=findings(data["metadata"], data["issues"]),
            warnings=data["warnings"], partial=bool(data["warnings"]),
            limitations=LIMITS, processing_time_ms=round((monotonic()-started)*1000, 3))
        store.save_analysis_result(db, owner, report)
        row.attributes = report.model_dump(mode="json", exclude={"findings"})
        db.commit()
        return report
    except Exception as error:
        if key is not None:
            db.rollback()
            store.mark_analysis_failed(db, owner, key)
            row.attributes = {"reason": "Document analysis failed."}
            db.commit()
        if isinstance(error, (Problem, SQLAlchemyError)):
            raise
        logger.error("%s document processing failed (%s)", request_id, type(error).__name__)
        raise Problem(503, "DOCUMENT_FAILED", "Document processing failed. Please retry.") from None
    finally:
        slots.release()
