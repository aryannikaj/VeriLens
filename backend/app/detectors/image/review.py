"""Optional, local second opinion for larger still images. Never assigns a verdict."""

import hashlib
from functools import lru_cache
from threading import Lock
from time import perf_counter

import numpy as np
from PIL import Image, ImageOps

from app.core.config import ROOT
from app.core.exceptions import Problem
from . import detector, model_loader, portrait_spectrum

DIRECTORY = ROOT / "model_weights/image/review"
REVISION = "30bf0e098d1d980e367015235e30dccc79f0f9019977ae0b3a012dd557bea30a"
SMOGY_REVISION = "fb9aadb85642d707f05b40191689d60f75b9a3e6"
HASHES = {
    "model.safetensors": "7076a3794f258075c499156c3f44d0d2528426694e74993549270d5d362b413b",
    "config.json": "d4bafde52656a7cf8798d7c31af22347765c2739b25dec5faf5c62d2ec8986a3",
    "preprocessor_config.json": "5f37dd312775083c2ca1bd85b5935989cb128eb7f803aae5ba88381e4a4786b5",
}
_lock = Lock()


def verify(path, digest):
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest:
            raise ValueError("Unexpected review model file")


def load_smogy(directory):
    from transformers import SwinForImageClassification, ViTImageProcessor

    for name, digest in HASHES.items():
        verify(directory / name, digest)
    model, info = SwinForImageClassification.from_pretrained(
        directory, local_files_only=True, use_safetensors=True, output_loading_info=True
    )
    if any(info.values()) or model.config.id2label != {0: "artificial", 1: "human"}:
        raise ValueError("Incompatible SMOGY checkpoint")
    processor = ViTImageProcessor.from_pretrained(directory, local_files_only=True)
    return model_loader.Bundle(processor, model.eval(), "cpu", 0, model.config.id2label)


@lru_cache(maxsize=1)
def _load():
    if (
        model_loader.SPECS["sdxl"]["revision"] != "b37fede8562cb72b89ec201c0987f96ba21b518a"
        or model_loader.SPECS["general"]["revision"] != "60e82406916921b823616bee33397baab38af3f0"
    ):
        raise ValueError("Review requires the evaluated base checkpoints")
    file = DIRECTORY / "ensemble.npz"
    verify(file, REVISION)
    with np.load(file, allow_pickle=False) as data:
        head = dict(data)
    return load_smogy(DIRECTORY), head


def load():
    with _lock:
        try:
            return _load()
        except (OSError, ValueError, RuntimeError, ImportError) as exc:
            raise Problem(
                503,
                "REVIEW_UNAVAILABLE",
                "Experimental review unavailable. Disable it or run ml/evaluation/install_review.py.",
            ) from exc


def frequency(image):
    with ImageOps.fit(image, (256, 256), method=Image.Resampling.LANCZOS) as crop:
        return portrait_spectrum.features(np.asarray(crop))


def predict(image, primary, review):
    smogy, head = review
    siglip = model_loader.load("general")
    start = perf_counter()
    captured = []
    # Reuse the three forward passes for both individual scores and the trained head.
    first, _, second = [
        detector.predict(image, "general", bundle, features=captured)
        for bundle in (primary, smogy, siglip)
    ]
    hidden, margins = zip(*captured)
    x = np.concatenate([*hidden, frequency(image), np.asarray(margins, dtype=np.float32)])
    z = np.clip((x - head["mean"]) / head["std"], -5, 5) * head["scale"]
    logit = z @ head["weight"] + head["bias"]
    if not np.isfinite(logit):
        raise ValueError("Invalid review score")
    score = float(1 / (1 + np.exp(-np.clip(logit, -80, 80))))
    first["inference_time_ms"] = round((perf_counter() - start) * 1000, 3)
    return first, second["synthetic_score"], score
