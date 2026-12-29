from time import perf_counter
from pathlib import Path
from functools import lru_cache
import hashlib

from app.preprocessing.image_preprocessing import preprocess
from .face_locator import locate, locate_video
from .result_processor import classify, scores


@lru_cache(maxsize=1)
def portrait_head(cropped=False):
    import numpy as np
    path = Path(__file__).with_name("face16.npz" if cropped else "portrait14.npz")
    if not path.exists():
        return None
    raw = path.read_bytes()
    expected = ("23a5d2feb291429ccb561082d7f5fa1c2b37e54d1be49fcad8df831b5d2285f1" if cropped
                else "2f89707359c3ce040b473a908c200a48ef7ef4dfac4dc96968903262c3bc2953")
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Portrait coefficients changed")
    from io import BytesIO
    with np.load(BytesIO(raw), allow_pickle=False) as params:
        return params["weight"], params["bias"].item()


def use_portrait_head(image, count, box):
    if count != 1 or box is None:
        return False
    # The medium-coverage comparison had real examples only at thumbnail sizes.
    minimum = .5 if max(image.size) <= 256 else .8
    return (box[2]-box[0])*(box[3]-box[1]) >= minimum*image.width*image.height


@lru_cache(maxsize=1)
def video_head():
    from io import BytesIO
    import numpy as np
    try:
        raw = Path(__file__).with_name("video_yunet.npz").read_bytes()
    except OSError:
        return None
    if hashlib.sha256(raw).hexdigest() != "5ad9e80eed405978b9e8f362df6e8403c98dfb5b7cbf7bf19853e1eb2cc98265":
        return None
    with np.load(BytesIO(raw), allow_pickle=False) as params:
        return params["weight"], params["bias"].item()


def predict(image, mode, bundle, *, portrait=False, cropped=False, video=False, features=None):
    """SigLIP and the facial ViT use distinct processors and label maps."""
    import torch
    locator = locate_video if video else locate
    count, box = locator(image) if mode == "facial" else (None, None)
    region = "full_image" if mode == "general" else "largest_face" if box else "none"
    output = dict(synthetic_score=None, other_class_score=None, raw_model_label=None)
    elapsed = None
    if region != "none":
        with torch.inference_mode():
            if box:
                with image.crop(box) as crop:
                    tensor = preprocess(crop, bundle)
            else:
                tensor = preprocess(image, bundle)
            start = perf_counter()
            head = portrait_head(cropped) if cropped or (portrait and use_portrait_head(image, count, box)) else None
            if cropped and head is None:
                raise ValueError("Missing face crop classifier")
            probe = video_head() if video and mode == "facial" else None
            if probe is not None:
                result = bundle.model(pixel_values=tensor, output_hidden_states=True)
                logits = result.logits
                states = result.hidden_states
                features = torch.cat([states[6][:,1:].mean(1), states[-1][:,0]], 1)
                weight, bias = probe
                output["swap_score"] = torch.sigmoid(features @ features.new_tensor(weight) + bias).item()
            elif features is not None and mode == "general":
                result = bundle.model(pixel_values=tensor, output_hidden_states=True)
                logits = result.logits
                margin = logits[0, bundle.positive] - logits[0, 1 - bundle.positive]
                features.append((result.hidden_states[-1].mean(1)[0].float().cpu().numpy(), margin.item()))
            elif head is None:
                logits = bundle.model(pixel_values=tensor).logits
            else:
                states = bundle.model(pixel_values=tensor, output_hidden_states=True).hidden_states
                features = torch.cat([states[6][:,1:].mean(1), states[-1][:,0]], 1)
                weight, bias = head
                logits = features.new_zeros((1,2))
                logits[:, bundle.positive] = features @ features.new_tensor(weight) + bias
                output["portrait_head"] = not cropped
            output.update(scores(logits, bundle))
            elapsed = round((perf_counter()-start)*1000, 3)
    score = output["synthetic_score"]
    return dict(**output, classification=classify(score, mode), model_score=score,
                score_type="uncalibrated_synthetic_class_score" if score is not None else None,
                region=region, faces_detected=count, faces_analyzed=int(box is not None),
                selected_face_bounding_box=box, inference_time_ms=elapsed)
