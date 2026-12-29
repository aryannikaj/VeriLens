from statistics import median
from threading import BoundedSemaphore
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
from app.schemas.video_detection import Frame, VideoReport, VideoSignal
from app.services import analysis_service as store
from app.services.file_service import validated_path

slots = BoundedSemaphore(settings.video_max_concurrent_inferences)
SIGNAL_ERRORS = (Problem, RuntimeError, OSError, ValueError, ImportError)

LIMITS = [
    "Only the largest suitable detected face in each sampled frame is analyzed. Other faces are excluded.",
    "The median is an uncalibrated frame score. It is not the probability that the video is fake.",
    "No motion, temporal consistency or audio analysis. Sampling can miss edits.",
    "Video thresholds have not been validated. Configured cutoffs are informational only and cannot establish authenticity.",
]


def summarize(frames, name):
    values = [getattr(f, name + "_score") for f in frames]
    scores = [v for v in values if v is not None]
    failed = any(getattr(f, name + "_status") == "unavailable" for f in frames)
    state = ("partial" if scores else "unavailable") if failed else ("available" if scores else "no_faces")
    spec = model_loader.SPECS[name]
    return VideoSignal(status=state, model_name=spec["id"], model_version=spec["revision"],
                       analyzed_frames=len(scores), skipped_frames=len(frames)-len(scores),
                       median_score=median(scores) if scores else None,
                       faces_analyzed=len(scores) if name == "facial" else None)


def score_frames(samples, mode="combined"):
    frames = [Frame(timestamp_seconds=t, score=None) for t, _ in samples]
    warnings = []
    signals = {}
    for name in (("general", "facial") if mode == "combined" else (mode,)):
        label = "Whole-frame" if name == "general" else "Facial"
        for frame in frames:
            setattr(frame, name + "_status", "unavailable")
        try:
            bundle = model_loader.load(name)
        except SIGNAL_ERRORS as exc:
            logger.warning("Video %s load failed (%s)", name, type(exc).__name__)
            warnings.append(f"{label} model unavailable. Check local model files and runtime.")
        else:
            failures = 0
            for frame, (_, path) in zip(frames, samples, strict=True):
                try:
                    with Image.open(path) as image:
                        result = detector.predict(image, name, bundle, video=name == "facial")
                    score = result["synthetic_score"]
                    if name == "general":
                        if score is None:
                            raise ValueError("Missing full-frame score")
                        frame.general_score = score
                        frame.general_status = "scored"
                    else:
                        frame.facial_score = score
                        frame.facial_status = "no_face" if score is None else "scored"
                        frame.faces_analyzed = int(score is not None)
                        frame.swap_score = result.get("swap_score")
                except SIGNAL_ERRORS as exc:
                    failures += 1
                    logger.warning("Video %s sample failed (%s)", name, type(exc).__name__)
            if failures:
                warnings.append(f"{label} analysis failed on {failures} of {len(frames)} samples.")
        signals[name] = summarize(frames, name)
    # Preserve legacy score fields as a single named signal, never a blend or fallback.
    for frame in frames:
        frame.score = frame.facial_score if mode == "facial" else frame.general_score
    return frames, signals, warnings


def analyze(db, owner, file, request_id, mode="combined"):
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Detector busy. Please retry shortly.")
    started = perf_counter()
    key = None
    try:
        with validated_path(file, MODULES["video"], request_id) as (upload, path):
            video.executable("ffmpeg")
            duration, track = video.probe(path)
            primary = "facial" if mode == "facial" else "general"
            spec = model_loader.SPECS[primary]
            row = store.create_analysis_record(db, owner, "video", upload.filename,
                                               upload.size_bytes, upload.extension)
            row.model_name, row.model_version = spec["id"], spec["revision"]
            store.update_analysis_status(db, owner, row.id, "processing")
            created, pending = row.created_at, row.id
            db.commit()
            key = pending
            with TemporaryDirectory(dir=settings.upload_directory) as folder:
                samples = video.extract(path, Path(folder), track)
                frames, signals, warnings = score_frames(samples, mode)

        swaps = [frame.swap_score for frame in frames if frame.swap_score is not None]
        primary_score = signals[primary].median_score
        usable = signals[primary].analyzed_frames
        limits = LIMITS[1:]
        if "general" in signals:
            limits.append("Whole-frame scores use a still-image model. Video compression and blur can affect scores. Brief edits may go unsampled.")
        facial = signals.get("facial")
        if facial:
            limits.extend([LIMITS[0], "OpenCV YuNet may miss dark, blurred or tilted faces."])
            if 0 < facial.analyzed_frames < len(frames) / 2:
                limits.append("Limited facial coverage. Fewer than half of samples had a scored face.")
        if swaps:
            limits.append("Video1-YuNet is a separate experimental face-swap model trained on 32 clips.")
        elif facial and facial.analyzed_frames:
            limits.append("Experimental face-swap score unavailable.")
        report = VideoReport(
            mode=mode, general=signals.get("general"), facial=facial, warnings=warnings, partial=bool(warnings),
            swap_score=median(swaps) if swaps else None,
            analysis_id=key, created_at=created, duration_seconds=duration,
            sampled_frames=len(frames), usable_frames=usable, skipped_frames=len(frames)-usable,
            frames=frames, model_score=primary_score, aggregate_score=primary_score,
            score_type=("uncalibrated_median_full_frame_score" if primary == "general" else "uncalibrated_median_facial_score") if usable else None,
            model_name=spec["id"], model_version=spec["revision"],
            thresholds=dict(low=settings.video_score_low_threshold, high=settings.video_score_high_threshold),
            limitations=limits, processing_time_ms=round((perf_counter()-started)*1000, 3))
        store.save_analysis_result(db, owner, report, metadata=report.model_dump(mode="json"))
        db.commit()
        return report
    except Exception as error:
        if key is not None:
            db.rollback()
            try:
                store.mark_analysis_failed(
                    db, owner, key,
                    reason=str(error) if isinstance(error, Problem) else "Video processing failed.",
                    processing_time_ms=round((perf_counter()-started)*1000, 3),
                )
                db.commit()
            except (SQLAlchemyError, ValueError, Problem):
                db.rollback()
                logger.error("Unable to record video failure for %s", key)
        if isinstance(error, (Problem, SQLAlchemyError)):
            raise
        logger.error("%s video processing failed (%s)", request_id, type(error).__name__)
        raise Problem(503, "VIDEO_FAILED", "Video processing failed. Please retry.") from None
    finally:
        slots.release()
