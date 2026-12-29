from math import isfinite
from app.core.config import settings


def classify(score, mode):
    if score is None:
        return "inconclusive"
    if not isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Invalid score")
    low, high = settings.thresholds(mode)
    if score >= high:
        return "synthetic"
    if score <= low:
        return "authentic"
    return "inconclusive"


def signal_band(score, mode):
    low, high = settings.thresholds(mode)
    return "Low" if score <= low else "High" if score >= high else "Intermediate"


def scores(logits, bundle):
    import torch
    if logits.shape != (1,2) or not torch.isfinite(logits).all():
        raise ValueError("Invalid classifier output")
    values = logits.float().softmax(dim=-1)[0]
    return dict(synthetic_score=values[bundle.positive].item(),
                other_class_score=values[1-bundle.positive].item(),
                raw_model_label=bundle.labels[int(values.argmax())])
