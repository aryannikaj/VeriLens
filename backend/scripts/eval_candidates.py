"""Compare five image checkpoints on the existing VeriLens portrait fixtures.

From backend, run venv/Scripts/python.exe scripts/eval_candidates.py --download
to fill the isolated cache. Omit --download for offline inference. --report reads
saved JSON without running models. Requires the original local research archives.
The face track uses the production locator, without custom portrait classifiers.
"""
import argparse
import csv
import gc
import json
import sys
from pathlib import Path
from statistics import fmean
from time import perf_counter

from download_image_models import ROOT, MODELS, digest, install_files

EVAL = ROOT.parent / "ml/evaluation"
CACHE = ROOT.parent / ".local/candidates"
NASA = "NHQ202604090002"
EXTRA = "hii"
sys.path.insert(0, str(EVAL))
sys.path.insert(0, str(ROOT))


CONFIG_HASHES = {
    "prithivMLmods": {
        "config.json": "b2a87a8b9c4fedab5ba35c3cd4cb3b3ba927c595c356a4897c7bd7713ea25565",
        "preprocessor_config.json": "445c77049d082004aa07593344d5e1f521f1198228bf586196f70ce7ae021414",
        "README.md": "2ed72ceae5900d3356cd86b995337d2bdd96fce3c1e1435279cbe17b3ebbde9f"
    },
    "Organika": {
        "config.json": "731cf7e077d0176022a89c542169bbee58a0b77ad7311d77deb1c5720c2ab6c2",
        "preprocessor_config.json": "5f37dd312775083c2ca1bd85b5935989cb128eb7f803aae5ba88381e4a4786b5",
        "README.md": "dd47998a64d2155bcd9b6a4034d1ae4ecbf413342dbeb735f273e51cd8a58276"
    },
    "dimaFacial": {
        "config.json": "11bf93504ca2fed8f285127f407b235739873a85d4ec182939a6f8faebb62d3d",
        "preprocessor_config.json": "a34861a24e781942424ad790b82bc99348404a2e64ea882de88c40905851698d",
        "README.md": "d0c0726bee490677ed340a8be6fdcdc1605fddd4bd938dc91f6112775f06c862"
    }
}


def candidates():
    specs = {key: dict(MODELS[key], path=ROOT / "model_weights/image" / key)
             for key in ("general", "facial")}
    for key, repo, rev, positive, negative, size, sha in [
        ("prithivMLmods", "prithivMLmods/Deep-Fake-Detector-v2-Model",
         "3a99ae26f52c7ac7c3a53103b6cf3a8b617f7093", "Deepfake", "Realism", 343223968,
         "88ac0939285009e3700cfc9b9a0912b14b092d200ef0df86efe4f2cf190ea4de"),
        ("Organika", "Organika/sdxl-detector",
         "b37fede8562cb72b89ec201c0987f96ba21b518a", "artificial", "human", 347498816,
         "f8809f67fbbf4b455b13aaebf2bfc90192e7c6c881fd8efce0eb51fba9a06e5c"),
        ("dimaFacial", "dima806/deepfake_vs_real_image_detection",
         "29e4cf9efc543845610045f6ba7e88e5cf9d9301", "Fake", "Real", 343223968,
         "b38e7d3de2be44b224cb4cffe881a0c4b75f7283c5d4a2017fbadd58bd41fdef"),
    ]:
        hashes = {"model.safetensors":sha, **CONFIG_HASHES[key]}
        specs[key] = dict(id=repo, revision=rev, positive=positive, negative=negative,
                          size=size, sha256=hashes, path=CACHE/key)
    return specs


def dataset(png):
    from general_compare import inputs
    from app.detectors.image.face_locator import locate
    from app.preprocessing.image_preprocessing import decode
    with (EVAL / "general_siglip.csv").open() as f:
        expected = [(r["id"], int(r["label"])) for r in csv.DictReader(f)]
    rows = [(key, y, im.copy()) for key, y, im in inputs()]
    if len(rows) != 56 or [(k,y) for k,y,_ in rows] != expected:
        raise ValueError("Local benchmark does not match the original 56 IDs and labels")
    with png.open("rb") as f:
        image, _ = decode(f, png.stat().st_size, "png")
    rows.append((EXTRA, 1, image))
    views = {"full": [], "face": []}
    for key, y, im in rows:
        views["full"].append((key, y, im))
        _, box = locate(im)
        if box:
            views["face"].append((key, y, im.crop(box)))
    return views


def metrics(rows):
    data = [r for r in rows if r["id"] != EXTRA]
    positives = sum(r["label"] for r in data)
    negatives = len(data) - positives
    if not positives or not negatives:
        raise ValueError("Both classes required")
    predicted = [r for r in data if r["score"] >= .5]
    tp = sum(r["label"] for r in predicted)
    fp = len(predicted) - tp
    pair = {r["id"]: r["score"] for r in rows}
    return dict(n=len(data), tp=tp, fp=fp, tn=negatives-fp, fn=positives-tp,
                accuracy=(tp+negatives-fp)/len(data), precision=tp/max(len(predicted),1),
                recall=tp/positives, f1=2*tp/(positives+len(predicted)), fpr=fp/negatives,
                nasa=pair.get(NASA), hii=pair.get(EXTRA), ms=fmean(r["ms"] for r in data))


def evaluate(spec, views):
    import torch
    from transformers import AutoImageProcessor, AutoModelForImageClassification
    path = spec["path"]
    for name, expected in spec["sha256"].items():
        if digest(path/name) != expected:
            raise ValueError(f"Checksum mismatch for {path/name}")
    processor = AutoImageProcessor.from_pretrained(path, use_fast=False, local_files_only=True,
                                                  trust_remote_code=False)
    model, info = AutoModelForImageClassification.from_pretrained(
        path, local_files_only=True, trust_remote_code=False, use_safetensors=True,
        output_loading_info=True)
    if any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")):
        raise ValueError(str(info))
    model.cpu().eval()
    labels = model.config.id2label
    if set(labels) != {0,1} or set(labels.values()) != {spec["positive"],spec["negative"]}:
        raise ValueError(f"Unexpected labels {labels}")
    idx = model.config.label2id[spec["positive"]]
    if labels[idx] != spec["positive"]:
        raise ValueError("Inconsistent labels")
    result = dict(model=spec["id"], revision=spec["revision"], architecture=type(model).__name__,
                  processor=type(processor).__name__, positive=idx, labels=labels)
    with torch.inference_mode():
        for view, examples in views.items():
            rows = []
            model(**processor(images=examples[0][2], return_tensors="pt"))
            for key, y, image in examples:
                x = processor(images=image, return_tensors="pt")
                start = perf_counter()
                logits = model(**x).logits
                elapsed = (perf_counter()-start)*1000
                if logits.shape != (1,2) or not torch.isfinite(logits).all():
                    raise ValueError("Invalid logits")
                score = logits.float().softmax(-1)[0,idx].item()
                rows.append(dict(id=key, label=y, score=score, ms=elapsed))
            result[view] = dict(metrics=metrics(rows), predictions=rows)
    return result


def show(results):
    for view in ("full","face"):
        print(f"\n{view} | cutoff 0.50 | CPU forward pass, batch 1 | NASA counted once, hii.png excluded")
        print("Model           N    Acc%   Prec% Recall%     F1%    FPR%   ms/img  NASA                   hii.png")
        for name, result in results.items():
            m = result[view]["metrics"]
            rates = " ".join(f"{100*m[k]:7.2f}" for k in ("accuracy","precision","recall","f1","fpr"))
            print(f"{name:14} {m['n']:2} {rates} {m['ms']:8.2f}  {str(m['nasa']):22} {m['hii']}")
        rank = lambda k: (results[k][view]["metrics"]["f1"], -results[k][view]["metrics"]["fpr"])
        if len(results) > 1:
            print("Best F1 (lower FPR breaks ties):", max(results,key=rank))
            challengers = [k for k in results if k not in MODELS]
            if challengers:
                print("Top challenger by F1:", max(challengers, key=rank))
    for r in results.values():
        print(r["model"], r["architecture"], r["processor"])


def main():
    specs = candidates()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png", type=Path, default=Path.home()/"Downloads/hii.png")
    parser.add_argument("--download", action="store_true", help="Fetch missing candidate files only")
    parser.add_argument("--only", choices=specs, nargs="+", default=list(specs))
    parser.add_argument("--report", action="store_true", help="Read previously saved results")
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True, parents=True)
    if not args.report:
        import torch
        torch.set_num_threads(4)
        views = dataset(args.png)
    results = {}
    for key in args.only:
        spec = specs[key]
        target = CACHE / (key+".json")
        if args.report:
            result = json.loads(target.read_text())
            if result["revision"] != spec["revision"]:
                raise ValueError("Stale result")
        else:
            if args.download and key not in MODELS:
                install_files(key, spec, spec["path"])
            print("Scoring", spec["id"], flush=True)
            result = evaluate(spec, views)
            target.write_text(json.dumps(result, indent=2))
            gc.collect()
        results[key] = result
    show(results)


if __name__ == "__main__":
    main()
