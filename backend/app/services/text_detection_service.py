from math import fsum
from threading import BoundedSemaphore
from time import perf_counter

from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.detectors.text import model
from app.schemas.text_detection import ChunkScore, TextDetectionReport
from app.services import analysis_service as store
from app.services.validation_service import validate_text

slots = BoundedSemaphore(1)

LIMITS = [
    "Scores are uncalibrated. False positives are possible and no authorship thresholds have been validated.",
    "For scored text, 0.25 or lower suggests human writing and 0.75 or higher suggests AI generation. Intermediate scores are inconclusive.",
    "Short passages, paraphrasing and mixed authorship can mislead the model.",
    "Token windows can cross sentence boundaries. A chunk score cannot establish who wrote any sentence.",
]


def exclusion(text):
    # Conservative product minimum, independent of the classifier score.
    if sum(any(c.isalpha() for c in word) for word in text.split()) < 30:
        return "Provide at least 30 words containing letters for a score."
    from langdetect import DetectorFactory, LangDetectException, detect_langs
    DetectorFactory.seed = 0
    try:
        languages = detect_langs(text)
    except LangDetectException:
        languages = []
    if not languages or languages[0].lang != "en" or languages[0].prob < .90:
        return "English could not be identified reliably. Only English passages are supported."
    return None


def aggregate(chunks):
    total = sum(chunk.token_count for chunk in chunks)
    return fsum(c.token_count * c.score for c in chunks) / total if total else None


def classify(score):
    if score is None:
        return "inconclusive"
    if score >= .75:
        return "ai_generated"
    if score <= .25:
        return "human_written"
    return "inconclusive"


def analyze(db, owner, text, request_id):
    started = perf_counter()
    counts = validate_text(text)
    if any(ord(char) < 32 and not char.isspace() for char in text):
        raise Problem(422, "INVALID_TEXT", "Submit plain text without control characters.")
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Detector busy. Please retry shortly.")
    key = None
    try:
        reason = exclusion(text)
        bundle = None if reason else model.load()
        row = store.create_analysis_record(db, owner, "text")
        row.model_name, row.model_version = model.SPEC["id"], model.SPEC["revision"]
        store.update_analysis_status(db, owner, row.id, "processing")
        pending, created = row.id, row.created_at
        db.commit()
        key = pending
        chunks = [] if reason else [ChunkScore(token_count=n, score=s) for n, s in model.predict(text, bundle)]
        score = aggregate(chunks)
        classification = classify(score)
        report = TextDetectionReport(
            classification=classification, analysis_id=key, created_at=created, word_count=counts.word_count,
            character_count=counts.character_count, chunk_count=len(chunks), chunks=chunks,
            reason=reason, model_score=score, aggregate_score=score,
            score_type="uncalibrated_token_weighted_mean" if score is not None else None,
            model_name=model.SPEC["id"], model_version=model.SPEC["revision"],
            limitations=LIMITS, processing_time_ms=round((perf_counter()-started)*1000, 3))
        store.save_analysis_result(db, owner, report)
        # Only the numeric chunk summaries and report fields are persisted.
        row.attributes = report.model_dump(mode="json")
        db.commit()
        return report
    except Exception as error:
        if key is not None:
            db.rollback()
            store.mark_analysis_failed(db, owner, key, reason="Text analysis failed.")
            db.commit()
        if isinstance(error, (Problem, SQLAlchemyError)):
            raise
        logger.error("%s text processing failed (%s)", request_id, type(error).__name__)
        raise Problem(503, "TEXT_FAILED", "Text analysis failed. Please retry.") from None
    finally:
        slots.release()
