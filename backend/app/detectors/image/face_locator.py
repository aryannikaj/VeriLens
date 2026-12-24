from threading import local
from app.core.config import settings

_state = local()


def cascade():
    import cv2
    if not hasattr(_state, "classifier"):
        classifier = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if classifier.empty():
            raise RuntimeError("Missing Haar cascade")
        _state.classifier = classifier
    return _state.classifier


def select(boxes, width, height):
    if not len(boxes):
        return None
    x, y, w, h = map(int, max(boxes, key=lambda b: int(b[2])*int(b[3])))
    if min(w, h) < settings.image_min_face_pixels:
        return None
    pad = round(max(w, h) * settings.image_face_padding)
    return (max(0, x-pad), max(0, y-pad), min(width, x+w+pad), min(height, y+h+pad))


def locate(image):
    import numpy as np
    scale = min(1, 1280 / max(image.size))
    size = tuple(max(1, round(v*scale)) for v in image.size)
    with image.convert("L") as gray:
        with gray.resize(size) as small:
            found = cascade().detectMultiScale(np.asarray(small), scaleFactor=1.1, minNeighbors=5)
    # The resized sides were rounded independently. Map the four edges back.
    sx, sy = image.width / size[0], image.height / size[1]
    boxes = []
    for x, y, w, h in found:
        left, top = round(x*sx), round(y*sy)
        boxes.append((left, top, round((x+w)*sx)-left, round((y+h)*sy)-top))
    return len(boxes), select(boxes, *image.size)
