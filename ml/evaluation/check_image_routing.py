"""Offline comparison against recorded SigLIP scores. Run from the repository root."""
import csv
import hashlib
from collections import Counter
from pathlib import Path

from prepare_spectrum import base, cache, out, np, Image
from general_compare import inputs
from app.detectors.image import whole_image
from app.detectors.image.result_processor import classify


def portraits():
    with np.load(cache / "spectrumTest.npz") as data:
        paths = dict(zip(data["keys"], data["files"]))
    with (out / "baseline.csv").open() as f:
        for row in csv.DictReader(f):
            path = base / paths[row["sha256"]]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
            with Image.open(path) as im:
                assert im.format == "JPEG"
                yield row["sha256"], int(row["label"]), float(row["score"]), im.convert("RGB"), im.format


def mixed():
    with Path(__file__).with_name("general_siglip.csv").open() as f:
        for row, (key, y, image) in zip(csv.DictReader(f), inputs(), strict=True):
            assert key == row["id"] and y == int(row["label"])
            # The original benchmark supplies decoded images without file formats.
            assert image.size != (256, 256)
            yield key, y, float(row["original"]), image, None


def compare(name, rows):
    counts = Counter()
    with (out.parent / f"routing_{name}.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "label", "baseline", "engine", "score", "classification"])
        for key, y, old, image, fmt in rows:
            engine, bundle, _, warning = whole_image.prepare(image, fmt)
            if warning:
                raise RuntimeError(warning)
            result = whole_image.predict(image, engine, bundle)
            score = result["model_score"]
            writer.writerow([key, y, old, engine, score, result["classification"]])
            counts[engine] += 1
            for run, value in [("old", old), ("new", score)]:
                counts[run, y, classify(value, "general")] += 1
                counts[run, "binary_correct"] += int((value >= .5) == y)
    print(name, counts, flush=True)


if __name__ == "__main__":
    compare("portraits", portraits())
    compare("mixed", mixed())
