"""Frequency and pixel residual statistics for unresized 256px face portraits."""
import hashlib
from functools import lru_cache
from pathlib import Path
from time import perf_counter
import cv2
import numpy as np

from .result_processor import classify

REVISION = "5b0c76a773302a012d501965e003a79fab1d0f3bccba042b4f71c5fb0e4125be"


@lru_cache(maxsize=1)
def load():
    from safetensors.torch import load as load_tensors
    raw = Path(__file__).with_name("portrait256.safetensors").read_bytes()
    if hashlib.sha256(raw).hexdigest() != REVISION:
        raise ValueError("Unexpected portrait model revision")
    state = load_tensors(raw)
    weight = state.pop("weight").item()
    params = {k[5:]: state.pop(k).numpy() for k in list(state) if k.startswith("freq.")}
    net = None
    if weight:
        net = network()
        net.load_state_dict(state)
        net.eval()
    return weight, net, params


def predict(image, bundle):
    import torch
    start = perf_counter()
    weight, net, params = bundle
    score = 0.
    if weight < 1:
        score = (1-weight)*float(probabilities(features(np.asarray(image)), params))
    if net is not None:
        with torch.inference_mode():
            x = torch.from_numpy(thumbnail(image).copy()).permute(2,0,1).float()/127.5-1
            score += weight*net(x.unsqueeze(0)).sigmoid().item()
    return dict(synthetic_score=score, other_class_score=1-score,
                raw_model_label="Fake" if score >= .5 else "Real",
                classification=classify(score, "general"), model_score=score,
                score_type="uncalibrated_synthetic_class_score", region="full_image",
                faces_detected=None, faces_analyzed=0, selected_face_bounding_box=None,
                inference_time_ms=round((perf_counter()-start)*1000, 3))


def features(rgb):
    if rgb.shape != (256, 256, 3):
        raise ValueError("Expected 256 x 256 RGB")
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    spectrum = np.log1p(np.abs(cv2.dct(gray)))
    pooled = cv2.resize(spectrum, (32, 32), interpolation=cv2.INTER_AREA)
    patch = gray.reshape(32,8,32,8).transpose(0,2,1,3).reshape(-1,64)
    # Use orthonormal 8x8 DCT bases on all blocks at once.
    coeff = np.abs(patch @ BASIS)
    residual = cv2.Laplacian(gray,cv2.CV_32F)
    phase = np.abs(residual).reshape(32,8,32,8).mean((0,2))
    auto = cv2.idct(cv2.dct(residual)**2)
    parts = [pooled, spectrum.mean(0), spectrum.mean(1), phase / (phase.mean()+1e-5),
             auto[:16,:16] / (auto[0,0]+1e-5), np.log1p(coeff.mean(0)),
             (coeff < .5).mean(0), (coeff < 2).mean(0)]
    for channel in cv2.split(cv2.cvtColor(rgb,cv2.COLOR_RGB2YCrCb)):
        diff = cv2.Laplacian(channel,cv2.CV_32F)
        parts.append(np.log1p(np.bincount(np.minimum(np.abs(diff),31).astype(int).ravel(),minlength=32)))
        parts.append(cv2.resize(np.log1p(np.abs(cv2.dct(diff))), (12,12), interpolation=cv2.INTER_AREA))
    return np.concatenate([a.ravel() for a in parts]).astype(np.float32)


BASIS = np.stack([cv2.dct(x.reshape(8,8)).ravel() for x in np.eye(64,dtype=np.float32)])


def probabilities(x, params):
    """Mean of three logits followed by the logistic function."""
    x = ((x-params["mean"])/params["std"]).clip(-6,6)
    outputs = []
    for k in range(3):
        h = x
        for j in range(3):
            h = h @ params[f"w{k}{j}"].T + params[f"b{k}{j}"]
            if j < 2:
                h = np.maximum(0, h)
        outputs.append(h[...,0])
    return 1/(1+np.exp(-np.mean(outputs,axis=0).astype(np.float64).clip(-60,60)))


def network():
    from torch import nn
    layers=[]
    channels=3
    for width in (24,48,80,128):
        layers += [nn.Conv2d(channels,width,3,stride=2,padding=1,bias=False),
                   nn.BatchNorm2d(width),nn.ReLU(),
                   nn.Conv2d(width,width,3,padding=1,bias=False),
                   nn.BatchNorm2d(width),nn.ReLU()]
        channels=width
    return nn.Sequential(*layers,nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Dropout(.25),nn.Linear(128,1))


def thumbnail(image):
    return np.asarray(image.resize((64,64)))
