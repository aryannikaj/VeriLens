import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from app.core.config import settings
from app.core.exceptions import Problem
from app.core.logging_config import logger

SPECS = json.loads(Path(__file__).with_name("manifest.json").read_text())
_cache = {}
_locks = {key: Lock() for key in SPECS}
_failed = set()


@dataclass(frozen=True)
class Bundle:
    processor: object
    model: object
    device: str
    positive: int
    labels: dict[int, str]


def directory(mode):
    return getattr(settings, f"image_model_{mode}_path")


def status(mode):
    if mode in _cache:
        return "ready"
    if _locks[mode].locked():
        return "loading"
    if any(not (directory(mode)/f).is_file() for f in SPECS[mode]["sha256"]):
        return "not_downloaded"
    return "unavailable" if mode in _failed else "not_loaded"


def mapping(mode, labels):
    spec = SPECS[mode]
    if set(labels) != {0, 1} or set(labels.values()) != {spec["positive"], spec["negative"]}:
        raise ValueError("Unexpected class labels")
    return next(index for index, label in labels.items() if label == spec["positive"])


def _load(mode):
    path = directory(mode)
    for name, expected in SPECS[mode]["sha256"].items():
        with (path / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError("Model artifact changed")
    if settings.model_offline_mode:
        os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    if mode == "general":
        from transformers import SiglipForImageClassification as Classifier, SiglipImageProcessor as Processor
    elif mode == "sdxl":
        from transformers import SwinForImageClassification as Classifier, ViTImageProcessor as Processor
    else:
        from transformers import ViTForImageClassification as Classifier, ViTImageProcessor as Processor
    device = settings.model_device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and not torch.cuda.is_available():
        raise Problem(503, "CUDA_UNAVAILABLE", "CUDA unavailable. Set MODEL_DEVICE=cpu and restart.")
    if device == "cpu":
        torch.set_num_threads(min(torch.get_num_threads(), 4))
    processor = Processor.from_pretrained(path, local_files_only=True)
    model, info = Classifier.from_pretrained(
        path, local_files_only=True, use_safetensors=True, trust_remote_code=False,
        output_loading_info=True)
    if any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")):
        raise ValueError("Incomplete model")
    config = model.config
    labels = config.id2label
    positive = mapping(mode, labels)
    size = getattr(config, "vision_config", config).image_size
    expected_type = {"general": "siglip", "sdxl": "swin", "facial": "vit"}[mode]
    if (config.model_type != expected_type or config.num_labels != 2
            or config.problem_type != "single_label_classification"
            or processor.size != {"height": size, "width": size}
            or any(config.label2id[label] != i for i, label in labels.items())):
        raise ValueError("Incompatible configuration")
    if mode == "facial":
        from .face_locator import cascade
        cascade()
    model.to(device).eval()
    return Bundle(processor, model, device, positive, labels)


def load(mode):
    with _locks[mode]:
        if mode not in _cache:
            try:
                _cache[mode] = _load(mode)
                _failed.discard(mode)
            except Exception as exc:
                _failed.add(mode)
                if isinstance(exc, Problem):
                    raise
                logger.error("Cannot load %s classifier (%s)", mode, type(exc).__name__)
                raise Problem(503, "MODEL_UNAVAILABLE",
                              "Image model unavailable. Run python scripts/download_image_models.py in backend and restart.") from None
        return _cache[mode]
