import hashlib
import json
import math
from pathlib import Path
from threading import Lock

from app.core.config import ROOT
from app.core.exceptions import Problem
from app.core.logging_config import logger

SPEC = json.loads(Path(__file__).with_name("manifest.json").read_text())
DIRECTORY = ROOT / "model_weights/text_modernbert"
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


def tokenizer_from_disk():
    from transformers import PreTrainedTokenizerFast
    # Use the pinned tokenizer graph directly, including its NFC normalizer.
    config = json.loads((DIRECTORY / "tokenizer_config.json").read_text())
    options = {k: config[k] for k in ("cls_token", "sep_token", "pad_token", "unk_token",
                                      "mask_token", "model_max_length")}
    return PreTrainedTokenizerFast(tokenizer_file=str(DIRECTORY / "tokenizer.json"), **options)


def _load():
    for name, digest in SPEC["sha256"].items():
        with (DIRECTORY / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Text model checksum mismatch")
    import torch
    from transformers import ModernBertForSequenceClassification
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    meta = json.loads((DIRECTORY / "detector-config.json").read_text())
    tokenizer = tokenizer_from_disk()
    classifier, info = ModernBertForSequenceClassification.from_pretrained(
        DIRECTORY, local_files_only=True, use_safetensors=True, output_loading_info=True,
        attn_implementation="sdpa", reference_compile=False, dtype=torch.float32)
    config = classifier.config
    temperature = float(meta["temperature"])
    if (any(info.get(k) for k in ("missing_keys", "mismatched_keys", "error_msgs", "unexpected_keys"))
            or meta["label_mapping"] != {"human": 0, "ai": 1}
            or config.id2label != {0: "HUMAN", 1: "AI"}
            or config.label2id != {"HUMAN": 0, "AI": 1}
            or not math.isfinite(temperature) or temperature <= 0
            or len(tokenizer) != config.vocab_size
            or not tokenizer.model_max_length == config.max_position_embeddings == meta["max_length"]
            or tokenizer.encode("") != [config.cls_token_id, config.sep_token_id]
            or tokenizer.pad_token_id != config.pad_token_id):
        raise ValueError("Incompatible text checkpoint")
    config.detector_temperature = temperature
    return tokenizer, classifier.cpu().eval()


def load():
    global _bundle, _failed
    with _lock:
        if _bundle is None:
            try:
                _bundle = _load()
                _failed = False
            except Exception as exc:
                _failed = True
                logger.error("Text model unavailable (%s)", type(exc).__name__)
                raise Problem(503, "TEXT_MODEL_UNAVAILABLE",
                              "Run python scripts/download_text_model.py in backend and restart the API.") from None
        return _bundle


def chunks(text, tokenizer):
    # Tokenize once. Balance windows so a long submission never leaves a tiny final fragment.
    ids = tokenizer.encode(text, add_special_tokens=False, truncation=False, verbose=False)
    capacity = min(512, tokenizer.model_max_length) - tokenizer.num_special_tokens_to_add(pair=False)
    count = (len(ids) + capacity - 1) // capacity
    for i in range(count):
        yield ids[i * len(ids) // count:(i + 1) * len(ids) // count]


def predict(text, bundle):
    import torch
    tokenizer, classifier = bundle
    with torch.inference_mode():
        for ids in chunks(text, tokenizer):
            tokens = [tokenizer.cls_token_id, *ids, tokenizer.sep_token_id]
            inputs = torch.tensor([tokens], dtype=torch.long)
            logits = classifier(input_ids=inputs, attention_mask=torch.ones_like(inputs)).logits
            if logits.shape != (1, 2) or not torch.isfinite(logits).all():
                raise ValueError("Invalid text classifier output")
            scaled = logits.float() / classifier.config.detector_temperature
            yield len(ids), scaled.softmax(-1)[0, classifier.config.label2id["AI"]].item()


def preload():
    """Warm the CPU path once. Missing weights must not disable unrelated endpoints."""
    if status() != "not_loaded":
        return
    try:
        list(predict("Local startup check.", load()))
    except Problem:
        logger.warning("Text model unavailable at startup")
    except Exception as exc:
        global _bundle, _failed
        with _lock:
            _bundle, _failed = None, True
        logger.warning("Text warmup failed (%s)", type(exc).__name__)
