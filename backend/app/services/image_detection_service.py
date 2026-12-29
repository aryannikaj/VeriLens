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
from app.detectors.image import model_loader, detector, whole_image, review as second_opinion
from app.detectors.image.explanation import explain
from app.detectors.image.result_processor import signal_band
from app.schemas.detection import Finding
from app.preprocessing.image_preprocessing import decode
from app.schemas.image_detection import ImageReport, Mode
from app.services import analysis_service as store
from app.services.file_service import validate_file

slots = BoundedSemaphore(settings.image_max_concurrent_inferences)


def whole_image_check(image, fmt, primary_label, *, compare_general=False, comparison_score=None):
    try:
        if compare_general:
            key, bundle, spec, warning = "general", model_loader.load("general"), model_loader.SPECS["general"], None
        else:
            key, bundle, spec, warning = whole_image.prepare(image, fmt)
        score = comparison_score if comparison_score is not None else whole_image.predict(image, key, bundle)["synthetic_score"]
        band = signal_band(score, "general")
        conflict = (primary_label, band) in {("authentic", "High"), ("synthetic", "Low")}
        if compare_general:
            return Finding(finding_type="comparison", severity="low" if conflict else "info",
                           description=f"SigLIP · {score:.4%} · {band} AI-generation signal (uncalibrated). {spec['id']} · {spec['revision']}"), conflict
        description = (f"Whole image · {band} AI-generation signal "
                       f"({score:.4f} / 1, uncalibrated). {spec['id']} · {spec['revision']}")
        if warning:
            description += " " + warning
        return Finding(finding_type="whole_image", severity="low" if warning or conflict else "info",
                       description=description), conflict
    except (Problem, RuntimeError, ValueError, OSError):
        logger.warning("Secondary whole-image check unavailable")
        if compare_general:
            return Finding(finding_type="fallback", severity="low",
                           description="SigLIP comparison unavailable. Only the SDXL detector scored this image."), False
        return Finding(finding_type="whole_image", severity="low",
                       description="Whole-image check unavailable. Only the facial crop was scored."), False


def analyze(db: Session, owner: UUID, file: UploadFile, mode: Mode, request_id: str, *, cropped=False, spectrum=False, review=False) -> ImageReport:
    spectrum = spectrum and mode == "general"
    cropped = cropped and mode == "facial"
    if not slots.acquire(blocking=False):
        raise Problem(503, "DETECTOR_BUSY", "Image detector busy. Please retry shortly.")
    try:
        started = perf_counter()
        upload = validate_file(file, MODULES["image"], request_id)
        file.file.seek(0)
        image, info = decode(file.file, upload.size_bytes, upload.extension)
        with image:
            if review and (mode != "general" or spectrum or min(image.size)<224 or max(image.size)<=256):
                raise Problem(422, "REVIEW_SIZE", "Review requires a whole image with both sides at least 224 px and one above 256 px.")
            review_bundle = None
            if cropped and image.size != (256,256):
                raise Problem(422, "CROP_SIZE", "Use a 256 × 256 face crop or turn off the crop classifier.")
            if cropped and detector.portrait_head(True) is None:
                raise Problem(503, "CROP_UNAVAILABLE", "Crop classifier missing. Turn off the crop classifier.")
            warning = None
            if mode == "general":
                if spectrum and (image.size != (256, 256) or info["format"] != "JPEG"):
                    raise Problem(422, "PORTRAIT_SIZE", "Choose an original 256 × 256 JPEG portrait or disable portrait mode.")
                engine, bundle, spec, warning = whole_image.prepare(image, info["format"], force_portrait=spectrum)
                if review:
                    if engine != "sdxl":
                        raise Problem(503, "REVIEW_UNAVAILABLE", "Install the SDXL detector before using review.")
                    review_bundle = second_opinion.load()
                spectrum = engine == "portrait_256"
                architecture = {"portrait_256": "Portrait classifier (256 px)", "sdxl": "Swin Transformer",
                                "general": "SigLIP"}[engine]
            else:
                bundle = model_loader.load(mode)
                spec = dict(id="VeriLens/face16", revision="23a5d2feb291429c") if cropped else model_loader.SPECS[mode]
                architecture = "Vision Transformer (ViT-B/16)"
            row = store.create_analysis_record(db, owner, "image", upload.filename,
                                               upload.size_bytes, info["format"])
            key, created = row.id, row.created_at
            row.model_name, row.model_version = spec["id"], spec["revision"]
            store.update_analysis_status(db, owner, key, "processing")
            db.commit()
            try:
                comparison_score = None
                if review_bundle:
                    output, comparison_score, review_score = second_opinion.predict(image, bundle, review_bundle)
                else:
                    output = (whole_image.predict(image, engine, bundle) if mode == "general" else
                              detector.predict(image, mode, bundle, portrait=True, cropped=cropped))
                portrait = output.pop("portrait_head", False)
                low, high = settings.thresholds(mode)
                observations, limits = explain(info, output, mode, low, high)
                if warning:
                    observations.append(Finding(finding_type="fallback", severity="low", description=warning))
                if mode == "general" and engine == "sdxl":
                    second, conflict = whole_image_check(image, info["format"], output["classification"],
                                                        compare_general=True, comparison_score=comparison_score)
                    observations.append(second)
                    if review_bundle:
                        output["review_score"] = review_score
                        band = signal_band(review_score, "general")
                        conflict |= (output["classification"], band) in {("authentic","High"), ("synthetic","Low")}
                        observations.append(Finding(finding_type="ensemble",severity="info",
                            description=f"Experimental ensemble · {review_score:.4%} · {band} AI-generation signal (uncalibrated). "
                                        f"VeriLens/OpenFake · {second_opinion.REVISION[:16]} · "
                                        f"Smogy/SMOGY-Ai-images-detector · {second_opinion.SMOGY_REVISION[:16]}"))
                        limits.append("Review reuses both detectors with SMOGY and frequency features. It can miss generated images. An opposing signal only changes a verdict to inconclusive.")
                    if conflict:
                        output["classification"] = "inconclusive"
                        observations.append(Finding(finding_type="conflict", severity="low",
                            description="One whole-image detector scored high and the other low. Neither score establishes the image’s origin."))
                    limits[0] = "Trained on SDXL and Wikimedia image pairs. Other generators and face swaps can be missed. Noncommercial model. Scores cannot establish authenticity."
                if spectrum:
                    limits[0] = "Trained on 256 × 256 JPEG face crops from one dataset. Resizing or recompression can change the score. It cannot prove authenticity."
                if mode == "facial" and not cropped and output["selected_face_bounding_box"]:
                    whole, conflict = whole_image_check(image, info["format"], output["classification"])
                    observations.append(whole)
                    if conflict:
                        output["classification"] = "inconclusive"
                        observations.append(Finding(finding_type="conflict", severity="low",
                            description="The face and whole-image signals disagree. The result is inconclusive."))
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
                    model=dict(name=spec["id"], revision=spec["revision"], device="cpu" if spectrum else bundle.device,
                               architecture="ViT-B/16 + portrait logistic head" if portrait or cropped else architecture),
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
