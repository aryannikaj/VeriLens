"""Extract frozen features offline. Run from the repository root after fetch_openfake."""

import argparse
import io
import json
import os
import sys
from hashlib import sha256
from time import perf_counter

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image, ImageOps
from fetch_openfake import CACHE, ROOT, WEIGHTS, HASHES, SMOGY_REV

sys.path.insert(0, str(ROOT / "backend"))
from app.detectors.image import model_loader, portrait_spectrum
from app.preprocessing.image_preprocessing import decode

VIEWS = ("original", "jpeg", "screen")
FEATURES = CACHE / "features-v1"


def views(image):
    # Re-encode a downscaled copy. This approximates sharing, not a platform codec.
    w, h = image.size
    scale = min(0.8, 960 / max(w, h))
    reduced = image.resize(
        (max(1, round(w * scale)), max(1, round(h * scale))), Image.Resampling.LANCZOS
    )
    buf = io.BytesIO()
    reduced.save(buf, "JPEG", quality=75, subsampling=2)
    with Image.open(buf) as jpeg:
        shared = jpeg.convert("RGB")
    screen = ImageOps.pad(image, (540, 900), method=Image.Resampling.BILINEAR, color="#191919")
    return [image, shared, screen]


def load(name):
    if name != "smogy":
        return model_loader.load(name)
    from transformers import SwinForImageClassification, ViTImageProcessor

    for file, expected in HASHES.items():
        if sha256((WEIGHTS / file).read_bytes()).hexdigest() != expected:
            raise ValueError(file)
    model, info = SwinForImageClassification.from_pretrained(
        WEIGHTS, local_files_only=True, use_safetensors=True, output_loading_info=True
    )
    if any(info.values()) or model.config.id2label != {0: "artificial", 1: "human"}:
        raise ValueError(f"Unexpected checkpoint: {info}")
    processor = ViTImageProcessor.from_pretrained(WEIGHTS, local_files_only=True)
    return model_loader.Bundle(processor, model.eval(), "cpu", 0, model.config.id2label)


def inputs(row):
    raw = (CACHE / row["id"]).read_bytes()
    if sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Changed input")
    image, _ = decode(io.BytesIO(raw), len(raw))
    return views(image)


def path_for(row, name):
    revision = SMOGY_REV if name == "smogy" else model_loader.SPECS[name]["revision"]
    return FEATURES / f"{name}-{revision[:10]}-{row['sha256']}.npz"


def extract(bundle, images):
    x = bundle.processor(images=images, return_tensors="pt").pixel_values.to(bundle.device)
    result = bundle.model(pixel_values=x, output_hidden_states=True)
    logits = result.logits.float()
    margin = (logits[:, bundle.positive] - logits[:, 1 - bundle.positive]).cpu().numpy()
    features = result.hidden_states[-1].mean(1).cpu().numpy()
    if not np.isfinite(features).all() or not np.isfinite(margin).all():
        raise ValueError("Non-finite output")
    return margin, features


def frequency(images):
    return np.stack(
        [
            portrait_spectrum.features(
                np.asarray(ImageOps.fit(img, (256, 256), method=Image.Resampling.LANCZOS))
            )
            for img in images
        ]
    )


def run(name, rows):
    import torch

    torch.set_num_threads(4)
    FEATURES.mkdir(parents=True, exist_ok=True)
    bundle = load(name)
    t = perf_counter()
    print(name, "ready", len(rows), flush=True)
    with torch.inference_mode():
        for i, row in enumerate(rows):
            target = path_for(row, name)
            if target.exists():
                continue
            images = inputs(row)
            margin, features = extract(bundle, images)
            extras = {"freq": frequency(images)} if name == "sdxl" else {}
            np.savez(target, margin=margin, features=features, **extras)
            if (i + 1) % 10 == 0:
                print(name, i + 1, round(perf_counter() - t, 1), flush=True)


def read(split):
    return json.loads((CACHE / f"{split}.json").read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--models",
        nargs="+",
        choices=["sdxl", "general", "smogy"],
        default=["sdxl", "general", "smogy"],
    )
    parser.add_argument("--splits", nargs="+", default=["train", "validation", "test", "phones"])
    args = parser.parse_args()
    rows = [r for s in args.splits for r in read(s)]
    for name in args.models:
        run(name, rows)
