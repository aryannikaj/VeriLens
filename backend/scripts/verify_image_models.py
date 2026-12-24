"""Offline benchmark on an authorized local portrait, with no database writes."""
import json
import os
import platform
import statistics
import sys
from pathlib import Path
from time import perf_counter

os.environ["HF_HUB_OFFLINE"] = "1"
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from app.detectors.image import model_loader, detector
from app.preprocessing.image_preprocessing import decode, preprocess

sample = Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/"ml/datasets/image/NHQ202604090002.jpg"
with sample.open("rb") as src:
    image, info = decode(src, sample.stat().st_size)
results = {}
with image:
    for mode in ("general", "facial"):
        start = perf_counter()
        bundle = model_loader.load(mode)
        load_ms = round((perf_counter()-start)*1000, 2)
        assert model_loader.load(mode) is bundle
        assert bundle.labels[bundle.positive] == model_loader.SPECS[mode]["positive"]
        tensor = preprocess(image, bundle)
        assert tensor.shape == (1,3,224,224)
        assert not bundle.model.training
        times = []
        for _ in range(4):
            start = perf_counter()
            prediction = detector.predict(image, mode, bundle)
            times.append(round((perf_counter()-start)*1000, 2))
            assert prediction["synthetic_score"] is not None, "Supply a frontal face photo"
            assert 0 <= prediction["synthetic_score"] <= 1
            assert abs(prediction["synthetic_score"]+prediction["other_class_score"]-1)<1e-5
        results[mode] = dict(device=bundle.device, revision=model_loader.SPECS[mode]["revision"],
                             shape=list(tensor.shape), dtype=str(tensor.dtype), labels=bundle.labels,
                             load_ms=load_ms, runs_ms=times, warm_median_ms=statistics.median(times[1:]),
                             last=prediction)
print(json.dumps(dict(sample=sample.name, cpu=platform.processor(), results=results), indent=2))
