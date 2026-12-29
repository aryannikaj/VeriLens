"""Prepare a new grouped split from the archive. Run from the repository root."""
import csv
import hashlib
import os
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "backend"))
from app.detectors.image.portrait_spectrum import features

archive = root / "ml/datasets/archive"
base = archive / "my_real_vs_ai_dataset/my_real_vs_ai_dataset"
cache = root / ".local/archive256"


def group(name):
    parts = name.split("_")
    if parts[0] == "dfdc":
        return "dfdc_" + parts[-3]
    if parts[0] == "celebdf":
        return name.split("_frame")[0]
    if parts[0] == "real":
        return name.rsplit("_", 1)[0]
    if parts[0] == "fake":
        # Keep different manipulation methods on the same pair together.
        return name.rsplit("_", 1)[0].replace(parts[1] + "_", "", 1)
    return name


def extract(path):
    try:
        with Image.open(base / path) as im:
            if im.size != (256, 256) or im.format != "JPEG":
                return None
            rgb = np.asarray(im.convert("RGB"))
        return hashlib.sha256(rgb).hexdigest(), features(rgb)
    except OSError:
        return None


def prepare():
    cache.mkdir(parents=True, exist_ok=True)
    rows = {}
    for split in ("train", "val", "test"):
        with (archive / f"{split}_labels.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                name = row["filename"]
                folder = {"1": "real", "0": "ai_images"}[row["label"]]
                assert Path(name).name == name and name not in rows
                rows[name] = folder
    files = {p.name: folder for folder in ("real", "ai_images") for p in (base / folder).glob("*.jpg")}
    assert rows == files, "CSV labels and folders disagree"
    with (base / "augmentation_log.csv").open() as f:
        excluded = {r["Augmented_Image"] for r in csv.DictReader(f)}
    names = sorted(n for n in rows if n not in excluded and not n.startswith("Aumented"))
    print("verified", len(rows), "excluded", len(rows)-len(names), flush=True)
    seen = {}
    (cache/"index.csv").unlink(missing_ok=True)
    x = np.lib.format.open_memmap(cache/"x.npy", mode="w+", dtype="float32",
                                  shape=(len(names), len(features(np.zeros((256,256,3), np.uint8)))))
    with ProcessPoolExecutor(6) as pool, (cache/"index.partial").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["index","sha256","synthetic","split","group"])
        for i in range(0, len(names), 5000):
            batch = names[i:i+5000]
            paths = [rows[n]+"/"+n for n in batch]
            for name, result in zip(batch, pool.map(extract, paths, chunksize=32)):
                if result is None:
                    continue
                key, vector = result
                label = int(rows[name] == "ai_images")
                if key in seen:
                    assert seen[key] == label, "conflicting labels"
                    continue
                idx = len(seen)
                seen[key] = label
                g = hashlib.sha256(("archive73:"+group(name)).encode()).hexdigest()
                bucket = int(g[:8],16) % 10
                split = "test" if bucket == 0 else "val" if bucket == 1 else "train"
                x[idx] = vector
                writer.writerow([idx,key,label,split,g])
            print(i+len(batch),len(seen),flush=True)
    x.flush()
    (cache/"index.partial").replace(cache/"index.csv")
    print("prepared",len(seen),flush=True)


if __name__ == "__main__":
    prepare()
