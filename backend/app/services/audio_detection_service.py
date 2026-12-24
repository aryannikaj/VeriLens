from statistics import fmean
from time import perf_counter
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.detectors.audio import model
from app.detectors.registry import MODULES
from app.preprocessing import audio
from app.schemas.audio_detection import AudioReport
from app.services import analysis_service as store
from app.services.file_service import validated_path
from app.services.image_detection_service import slots

LIMITS = [
    "Scores are uncalibrated. No audio decision threshold has been independently validated.",
    "Speech only. The model cannot identify speakers or determine whether a voice was cloned.",
    "Noise, compression, language, accents and unfamiliar generators can affect results.",
    "The model was trained on English speech. Quiet sections may be skipped. Non-speech can produce misleading scores.",
]


def analyze(db, owner, file, request_id):
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Detector busy. Please retry shortly.")
    started = perf_counter()
    key = None
    try:
        with validated_path(file, MODULES["audio"], request_id) as (upload, path):
            expected = audio.probe(path)
            bundle = model.load()
            rate = bundle[0].sampling_rate
            samples = audio.decode(path, rate, expected)
        chunks, skipped = audio.segments(samples, rate)
        row = store.create_analysis_record(db, owner, "audio", upload.filename,
                                           upload.size_bytes, upload.extension)
        row.model_name, row.model_version = model.SPEC["id"], model.SPEC["revision"]
        store.update_analysis_status(db, owner, row.id, "processing")
        created, pending = row.created_at, row.id
        db.commit()
        key = pending
        head = model.conversion_head()
        pairs = [model.score_both(chunk, bundle, head) for chunk in chunks]
        score = fmean(value for value, _ in pairs)
        limits = LIMITS + (["The conversion check used eight speakers and one conversion method. Noise can hide conversions and real speech can be flagged."]
                           if head else ["The optional voice conversion classifier is unavailable."])
        report = AudioReport(
            analysis_id=key, created_at=created, duration_seconds=len(samples)/rate,
            sample_rate=rate, segments_analyzed=len(chunks), segments_skipped=skipped,
            model_score=score, model_name=model.SPEC["id"], model_version=model.SPEC["revision"],
            conversion_score=fmean(value for _, value in pairs) if head else None,
            conversion_revision=model.PROBE_HASH[:16] if head else None,
            limitations=limits, processing_time_ms=round((perf_counter()-started)*1000, 3))
        store.save_analysis_result(db, owner, report)
        row.attributes = report.model_dump(mode="json")
        db.commit()
        return report
    except Exception as error:
        if key is not None:
            db.rollback()
            store.mark_analysis_failed(db, owner, key)
            row.attributes = {"reason": "Speech analysis failed."}
            row.processing_time_ms = round((perf_counter()-started)*1000, 3)
            db.commit()
        if isinstance(error, (Problem, SQLAlchemyError)):
            raise
        logger.error("%s speech processing failed (%s)", request_id, type(error).__name__)
        raise Problem(503, "AUDIO_FAILED", "Speech analysis failed. Please retry.") from None
    finally:
        slots.release()
