from statistics import fmean
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter

from PIL import Image
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.detectors.image import detector, model_loader
from app.detectors.registry import MODULES
from app.preprocessing import video
from app.schemas.video_detection import Frame, VideoReport
from app.services import analysis_service as store
from app.services.file_service import validated_path
from app.services.image_detection_service import slots

LIMITS = [
    "Only the largest suitable detected face in each sampled frame is analyzed. Other faces are excluded.",
    "The mean is an uncalibrated frame score. It is not the probability that the video is fake.",
    "No motion, temporal consistency or audio analysis. Sampling can miss edits.",
    "Video thresholds are unevaluated. This result cannot establish authenticity.",
]


def score_frames(samples):
    bundle = model_loader.load("facial")
    frames = []
    for timestamp, path in samples:
        with Image.open(path) as image:
            result = detector.predict(image, "facial", bundle, video=True)
        frames.append(Frame(timestamp_seconds=timestamp, score=result["synthetic_score"],
                            swap_score=result.get("swap_score")))
    valid = [frame.score for frame in frames if frame.score is not None]
    return frames, len(valid), fmean(valid) if valid else None


def analyze(db, owner, file, request_id):
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Detector busy. Please retry shortly.")
    started = perf_counter()
    key = None
    try:
        with validated_path(file, MODULES["video"], request_id) as (upload, path):
            video.executable("ffmpeg")
            duration, track = video.probe(path)
            spec = model_loader.SPECS["facial"]
            row = store.create_analysis_record(db, owner, "video", upload.filename,
                                               upload.size_bytes, upload.extension)
            row.model_name, row.model_version = spec["id"], spec["revision"]
            store.update_analysis_status(db, owner, row.id, "processing")
            created, pending = row.created_at, row.id
            db.commit()
            key = pending
            with TemporaryDirectory(dir=settings.upload_directory) as folder:
                samples = video.extract(path, Path(folder), track)
                frames, usable, mean = score_frames(samples)

        swaps = [frame.swap_score for frame in frames if frame.swap_score is not None]
        limits = LIMITS.copy()
        if swaps:
            limits.append("Video1 is an experimental, uncalibrated mean face-swap score trained on 32 clips. It may miss other edits.")
        elif usable:
            limits.append("Experimental face-swap score unavailable.")
        report = VideoReport(
            swap_score=fmean(swaps) if swaps else None,
            analysis_id=key, created_at=created, duration_seconds=duration,
            sampled_frames=len(frames), usable_frames=usable, skipped_frames=len(frames)-usable,
            frames=frames, model_score=mean, aggregate_score=mean,
            score_type="uncalibrated_mean_facial_score" if usable else None,
            model_name=spec["id"], model_version=spec["revision"],
            thresholds=dict(low=settings.video_score_low_threshold, high=settings.video_score_high_threshold),
            limitations=limits, processing_time_ms=round((perf_counter()-started)*1000, 3))
        store.save_analysis_result(db, owner, report)
        row.attributes = report.model_dump(mode="json")
        db.commit()
        return report
    except Exception as error:
        if key is not None:
            db.rollback()
            store.mark_analysis_failed(db, owner, key)
            row.attributes = {"reason": str(error) if isinstance(error, Problem) else "Video processing failed."}
            row.processing_time_ms = round((perf_counter()-started)*1000, 3)
            db.commit()
        if isinstance(error, (Problem, SQLAlchemyError)):
            raise
        logger.error("%s video processing failed (%s)", request_id, type(error).__name__)
        raise Problem(503, "VIDEO_FAILED", "Video processing failed. Please retry.") from None
    finally:
        slots.release()
