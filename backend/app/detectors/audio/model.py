import hashlib
import json
from pathlib import Path
from threading import Lock
from functools import lru_cache
from io import BytesIO

from app.core.config import ROOT
from app.core.exceptions import Problem
from app.core.logging_config import logger

SPEC = json.loads(Path(__file__).with_name("manifest.json").read_text())
DIRECTORY = ROOT / "model_weights/audio"
_lock = Lock()
_bundle = None
_failed = False


def status():
    if _bundle is not None:
        return "ready"
    if _lock.locked():
        return "loading"
    if any(not (DIRECTORY / name).is_file() for name in SPEC["sha256"]):
        return "not_downloaded"
    return "unavailable" if _failed else "not_loaded"


def mapping(config):
    labels = config.label2id
    if (set(labels) != {"real", "fake"} or set(labels.values()) != {0, 1}
            or config.id2label != {i: label for label, i in labels.items()}):
        raise ValueError("Incompatible speech labels")
    return labels["fake"]


def _load():
    for name, digest in SPEC["sha256"].items():
        with (DIRECTORY / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Speech model checksum mismatch")
    import torch
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForSequenceClassification
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    processor = Wav2Vec2FeatureExtractor.from_pretrained(DIRECTORY, local_files_only=True)
    classifier, info = Wav2Vec2ForSequenceClassification.from_pretrained(
        DIRECTORY, local_files_only=True, use_safetensors=True, output_loading_info=True)
    if (any(info.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs"))
            or processor.sampling_rate != 16000 or not processor.do_normalize
            or not processor.return_attention_mask or classifier.config.num_labels != 2):
        raise ValueError("Unexpected speech model configuration")
    return processor, classifier.cpu().eval(), mapping(classifier.config)


def load():
    global _bundle, _failed
    with _lock:
        if _bundle is None:
            try:
                _bundle = _load()
                _failed = False
            except Exception as error:
                _failed = True
                logger.error("Speech model load failed (%s)", type(error).__name__)
                raise Problem(503, "AUDIO_MODEL_UNAVAILABLE",
                              "Speech model unavailable. Run python scripts/download_audio_model.py in backend and restart.") from None
        return _bundle


PROBE_HASH = "da932c4f8127b9165234936ff81e823ec34fababe6bbf011fc798ce9414493fc"


@lru_cache(maxsize=1)
def conversion_head():
    import numpy as np
    path = Path(__file__).with_name("speech_probe.npz")
    if not path.exists():
        return None
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PROBE_HASH:
        logger.warning("Voice conversion classifier checksum mismatch")
        return None
    with np.load(BytesIO(raw), allow_pickle=False) as params:
        return params["weight"], params["bias"].item()


def conversion_features(states):
    import torch
    return torch.cat([fn(states[k], dim=1) for k in (3, 9)
                      for fn in (torch.mean, torch.std)], dim=1)


def score_both(samples, bundle, head):
    import torch
    processor, classifier, positive = bundle
    with torch.inference_mode():
        inputs = processor(samples, sampling_rate=processor.sampling_rate, return_tensors="pt")
        result = classifier(**inputs, output_hidden_states=head is not None)
        logits = result.logits
        if logits.shape != (1, 2) or not torch.isfinite(logits).all():
            raise ValueError("Invalid speech model output")
        converted = None
        if head is not None:
            weights, bias = head
            features = conversion_features(result.hidden_states)
            converted = torch.sigmoid(features @ features.new_tensor(weights) + bias).item()
        return logits.float().softmax(dim=-1)[0, positive].item(), converted


def score(samples, bundle):
    return score_both(samples, bundle, None)[0]
