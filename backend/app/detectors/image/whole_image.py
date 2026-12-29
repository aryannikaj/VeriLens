"""Select a still-image classifier without changing document or screenshot scoring."""
from app.core.exceptions import Problem
from . import detector, model_loader, portrait_spectrum


def has_portrait(image):
    _, box = detector.locate(image)
    if box:
        return True
    # Second pass only for 256px JPEGs. Do not change video or facial crops.
    import cv2
    import numpy as np
    alt = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
    if alt.empty():
        return False
    with image.convert("L") as gray:
        pixels = cv2.equalizeHist(np.asarray(gray))
    return len(alt.detectMultiScale(pixels, scaleFactor=1.05, minNeighbors=5, minSize=(64, 64))) > 0


def select_model(image, fmt):
    if image.size == (256, 256) and fmt == "JPEG":
        if has_portrait(image):
            return "portrait_256"
    if min(image.size) >= 224 and max(image.size) > 256:
        return "sdxl"
    return "general"


def prepare(image, fmt, *, force_portrait=False):
    key = "portrait_256" if force_portrait else select_model(image, fmt)
    warning = None
    if key == "portrait_256":
        try:
            bundle = portrait_spectrum.load()
        except (OSError, ValueError, RuntimeError):
            raise Problem(503, "PORTRAIT_UNAVAILABLE", "Portrait model unavailable. Check portrait256.safetensors.") from None
        spec = dict(id="VeriLens/portrait256", revision=portrait_spectrum.REVISION[:16])
        return key, bundle, spec, warning
    if key == "sdxl" and model_loader.status(key) == "not_downloaded":
        warning = "SDXL detector missing. Used SigLIP instead. Run python scripts/download_image_models.py in backend."
        key = "general"
    return key, model_loader.load(key), model_loader.SPECS[key], warning


def predict(image, key, bundle):
    if key == "portrait_256":
        return portrait_spectrum.predict(image, bundle)
    return detector.predict(image, "general", bundle)
