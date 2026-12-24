from threading import BoundedSemaphore
from time import perf_counter
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.detectors.registry import MODULES
from app.detectors.image import model_loader, detector
from app.detectors.image.explanation import explain
from app.detectors.image.result_processor import signal_band
from app.schemas.detection import Finding
from app.preprocessing.image_preprocessing import decode
from app.schemas.image_detection import ImageReport, Mode
from app.services import analysis_service as store
from app.services.file_service import validate_file

slots = BoundedSemaphore(settings.image_max_concurrent_inferences)


def whole_image_check(image):
    try:
        prediction = detector.predict(image, "general", model_loader.load("general"))
        score = prediction["synthetic_score"]
        spec = model_loader.SPECS["general"]
        return Finding(finding_type="whole_image", severity="info", description=(
            f"Whole image · {signal_band(score, 'general')} AI-generation signal "
            f"({score:.4f} / 1, uncalibrated). {spec['id']} · {spec['revision']}"))
    except (Problem, RuntimeError, ValueError, OSError):
        logger.warning("Secondary whole-image check unavailable")
        return Finding(finding_type="whole_image", severity="warning",
                       description="Whole-image check unavailable. Only the facial crop was scored.")


def analyze(db: Session, owner: UUID, file: UploadFile, mode: Mode, request_id: str, *, cropped=False) -> ImageReport:
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Image detector busy. Please retry shortly.")
    try:
        started = perf_counter()
        upload = validate_file(file, MODULES["image"], request_id)
        file.file.seek(0)
        image, info = decode(file.file, upload.size_bytes, upload.extension)
        with image:
            if cropped and image.size != (256,256):
                raise Problem(422, "CROP_SIZE", "Use a 256 × 256 face crop or turn off the crop classifier.")
            if cropped and detector.portrait_head(True) is None:
                raise Problem(503, "CROP_UNAVAILABLE", "Crop classifier missing. Turn off the crop classifier.")
            bundle = model_loader.load(mode)
            spec = dict(id="VeriLens/face16", revision="23a5d2feb291429c") if cropped else model_loader.SPECS[mode]
            row = store.create_analysis_record(db, owner, "image", upload.filename,
                                               upload.size_bytes, info["format"])
            key, created = row.id, row.created_at
            row.model_name, row.model_version = spec["id"], spec["revision"]
            store.update_analysis_status(db, owner, key, "processing")
            db.commit()
            try:
                output = detector.predict(image, mode, bundle, portrait=True, cropped=cropped)
                portrait = output.pop("portrait_head", False)
                low, high = settings.thresholds(mode)
                observations, limits = explain(info, output, mode, low, high)
                if mode == "facial" and not cropped and output["selected_face_bounding_box"]:
                    observations.append(whole_image_check(image))
                    limits.append("A generated portrait can have a low facial score. Whole-image and facial scores measure different patterns and can disagree.")
                if cropped:
                    limits[0] = ("Experimental 256 × 256 crop classifier. Evaluated on one dataset only. "
                                 "Scores cannot establish authenticity.")
                if portrait:
                    spec = dict(id="VeriLens/portrait14", revision="2f89707359c3ce04")
                    limits[0] = ("Experimental cropped-portrait classifier. It flagged all four real "
                                 "photos in a separate wide-portrait check. It cannot establish authenticity.")
                    limits.append("Trained on cropped photographs and generated faces. Face swaps were not evaluated.")
                    if max(image.size) <= 256:
                        limits.append("Small portrait scores are sensitive to resizing. The thumbnail check included few generated faces and missed a synthetic example.")
                result = ImageReport(
                    analysis_id=key, mode=mode, created_at=created, **output,
                    model_name=spec["id"], model_version=spec["revision"],
                    model=dict(name=spec["id"], revision=spec["revision"], device=bundle.device,
                               architecture="SigLIP" if mode == "general" else
                               "ViT-B/16 + portrait logistic head" if portrait or cropped else "Vision Transformer (ViT-B/16)"),
                    image_info=info, thresholds=dict(low=low, high=high),
                    findings=observations, limitations=limits,
                    processing_time_ms=round((perf_counter()-started)*1000, 3))
                store.save_analysis_result(db, owner, result)
                row.attributes = result.model_dump(mode="json", exclude={"findings"})
                db.commit()
                return result
            except Exception as error:
                db.rollback()
                logger.error("%s image processing failed (%s)", request_id, type(error).__name__)
                store.mark_analysis_failed(db, owner, key)
                row.attributes = {"mode":mode, "reason":"Image processing failed."}
                db.commit()
                if isinstance(error, SQLAlchemyError):
                    raise
                raise Problem(503, "INFERENCE_FAILED", "Image processing failed. Please retry.") from None
    finally:
        slots.release()
