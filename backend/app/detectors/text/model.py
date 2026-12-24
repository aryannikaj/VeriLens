import hashlib
import json
from pathlib import Path
from threading import Lock

from app.core.config import ROOT
from app.core.exceptions import Problem
from app.core.logging_config import logger

SPEC = json.loads(Path(__file__).with_name("manifest.json").read_text())
DIRECTORY = ROOT / "model_weights/text"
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


def _load():
    for name, digest in SPEC["sha256"].items():
        with (DIRECTORY / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Text model checksum mismatch")
    import torch
    from transformers import RobertaForSequenceClassification, RobertaTokenizerFast
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    tokenizer = RobertaTokenizerFast.from_pretrained(DIRECTORY, local_files_only=True)
    classifier, info = RobertaForSequenceClassification.from_pretrained(
        DIRECTORY, local_files_only=True, use_safetensors=True, output_loading_info=True)
    config = classifier.config
    # This checkpoint also stores a pooler. Transformers disables it for sequence classification.
    unused = {"roberta.pooler.dense.bias", "roberta.pooler.dense.weight"}
    if (any(info.get(k) for k in ("missing_keys", "mismatched_keys", "error_msgs"))
            or set(info["unexpected_keys"]) - unused
            or config.id2label != {0: "Fake", 1: "Real"}
            or config.label2id != {"Fake": 0, "Real": 1}
            or len(tokenizer) != config.vocab_size
            or tokenizer.model_max_length != config.max_position_embeddings - config.pad_token_id - 1):
        raise ValueError("Incompatible text checkpoint")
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
    capacity = tokenizer.model_max_length - tokenizer.num_special_tokens_to_add(pair=False)
    count = (len(ids) + capacity - 1) // capacity
    for i in range(count):
        yield ids[i * len(ids) // count:(i + 1) * len(ids) // count]


def predict(text, bundle):
    import torch
    tokenizer, classifier = bundle
    with torch.inference_mode():
        for ids in chunks(text, tokenizer):
            tokens = tokenizer.build_inputs_with_special_tokens(ids)
            inputs = torch.tensor([tokens], dtype=torch.long)
            logits = classifier(input_ids=inputs, attention_mask=torch.ones_like(inputs)).logits
            if logits.shape != (1, 2) or not torch.isfinite(logits).all():
                raise ValueError("Invalid text classifier output")
            yield len(ids), logits.float().softmax(-1)[0, classifier.config.label2id["Fake"]].item()
