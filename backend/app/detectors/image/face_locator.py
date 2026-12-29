from threading import local
from pathlib import Path
from hashlib import sha256
from app.core.config import settings

_state = local()


def video_locator():
    """Keep YuNet's mutable input size local to each worker."""
    import cv2
    if not hasattr(_state, "yunet"):
        path = Path(__file__).with_name("yunet.onnx")
        if sha256(path.read_bytes()).hexdigest() != "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4":
            raise RuntimeError("Unexpected YuNet weights")
        _state.yunet = cv2.FaceDetectorYN.create(str(path), "", (320, 320), 0.75)
    return _state.yunet


def locate_video(image):
    import cv2
    import numpy as np
    try:
        net = video_locator()
        net.setInputSize(image.size)
        _, faces = net.detect(cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR))
    except cv2.error as exc:
        raise RuntimeError("Video face detection failed") from exc
    if faces is None:
        return 0, None
    boxes = [row[:4] for row in faces if min(row[2:4]) >= settings.image_min_face_pixels]
    return len(faces), select(boxes, *image.size)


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
