"""Cache per-clip ViT outputs for the local video pilot. Run from project root."""
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import numpy as np
from PIL import Image
import portrait14 as p
from app.preprocessing import video
from app.detectors.image.face_locator import locate_video
from app.core.exceptions import Problem

folder = p.data / "videoPilot"


def extract(path):
    with TemporaryDirectory() as temp:
        clip = Path(temp) / "clip.mp4"
        video.run("ffmpeg", ["-nostdin", *video.source(path), "-map", "0:v:0",
                             "-t", "8", "-c:v", "copy", str(clip)], 20)
        _, seconds = video.probe(clip)
        faces = []
        for _, frame in video.extract(clip, Path(temp), seconds):
            with Image.open(frame) as image:
                _, box = locate_video(image)
                if box:
                    faces.append(image.crop(box))
        return p.features(faces) if faces else np.empty((0, 1537))


if __name__ == "__main__":
    p.model = p.load("facial")
    manifest = json.loads(Path(__file__).with_name("video_sources.json").read_text())
    for source in manifest["paths"]:
        path = folder / Path(source).name
        cache = path.with_suffix(".yunet.npy")
        if cache.exists():
            continue
        try:
            x = extract(path)
            np.save(cache, x)
            print(path.name, len(x), flush=True)
        except Problem as error:
            print(path.name, str(error), flush=True)

