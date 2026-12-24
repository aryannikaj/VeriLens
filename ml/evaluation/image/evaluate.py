"""Offline, fixed-test evaluation. Transforms never overwrite the input photos."""
import csv
import hashlib
import json
import random
import sys
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from PIL import Image, ImageFilter
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             confusion_matrix, roc_auc_score, ConfusionMatrixDisplay, RocCurveDisplay)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT / "ml/datasets/image"
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import settings
from app.detectors.image.model_loader import load, SPECS
from app.detectors.image.detector import predict
from app.preprocessing.image_preprocessing import decode


def divide(a, b):
    return float(a / b) if b else None


def metrics(rows, threshold):
    scored = [r for r in rows if r["score"] is not None]
    decided = [r for r in rows if r["classification"] != "inconclusive"]
    correct = sum((r["classification"] != "likely_authentic") == r["label"] for r in decided)
    labels = [r["label"] for r in scored]
    values = [r["score"] for r in scored]
    preds = [int(score >= threshold) for score in values]
    matrix = confusion_matrix(labels, preds, labels=[0,1])
    tn, fp, fn, tp = matrix.ravel()
    return dict(total=len(rows), scored=len(scored), no_face=len(rows)-len(scored),
                binary_threshold=threshold, confusion_matrix=matrix.tolist(),
                accuracy=accuracy_score(labels, preds) if labels else None,
                precision=precision_score(labels, preds, zero_division=0) if labels else None,
                recall=recall_score(labels, preds, zero_division=0) if labels else None,
                f1=f1_score(labels, preds, zero_division=0) if labels else None,
                roc_auc=roc_auc_score(labels, values) if len(set(labels))==2 else None,
                false_positive_rate=divide(fp,fp+tn), false_negative_rate=divide(fn,fn+tp),
                inconclusive_rate=divide(len(rows)-len(decided),len(rows)),
                coverage=divide(len(decided),len(rows)), selective_accuracy=divide(correct,len(decided)))


def variants(image):
    yield "baseline", image
    buffer = BytesIO()
    image.save(buffer,"JPEG",quality=65)
    with Image.open(buffer) as jpeg:
        jpeg.load()
        yield "jpeg65", jpeg
    for edge in (512,256):
        scale = edge/max(image.size)
        with image.resize(tuple(max(1,round(v*scale)) for v in image.size),Image.Resampling.LANCZOS) as small:
            yield f"resize{edge}", small
    with image.filter(ImageFilter.GaussianBlur(1)) as blur:
        yield "blur1", blur
    w,h = image.size
    with image.crop((w//20,h//20,w-w//20,h-h//20)) as crop:
        yield "center90", crop


def samples(config):
    for sample in config["samples"]:
        path = DATA/sample["file"]
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream,"sha256").hexdigest()
            stream.seek(0)
            rgb, _ = decode(stream, path.stat().st_size)
        if "panel" in sample:
            col, row = sample["panel"]%2, sample["panel"]//2
            w, h = rgb.width//2, rgb.height//2
            with rgb:
                panel = rgb.crop((col*w,row*h,(col+1)*w,(row+1)*h))
            rgb = panel
        with rgb:
            yield sample, digest, rgb


def plots(rows, output, threshold, mode):
    scored = [r for r in rows if r["score"] is not None]
    labels = [r["label"] for r in scored]
    scores = [r["score"] for r in scored]
    for name in ("confusion_matrix", "roc_curve"):
        fig, ax = plt.subplots(figsize=(6,5), layout="constrained")
        if name == "confusion_matrix":
            ConfusionMatrixDisplay.from_predictions(labels,[int(s>=threshold) for s in scores],
                labels=[0,1],display_labels=["Photo","Synthetic"],cmap="Blues",colorbar=False,ax=ax)
        elif len(set(labels))==2:
            RocCurveDisplay.from_predictions(labels,scores,ax=ax)
            ax.plot([0,1],[0,1],"--",color="gray")
        else:
            ax.text(.1,.5,"Insufficient scored classes")
        ax.set_title(f"{mode.title()} · baseline · {len(labels)} scored")
        fig.savefig(output/(name+".png"),dpi=140)
        plt.close(fig)


def paired(baseline, variant, threshold):
    original = {r["id"]: r for r in baseline}
    changed = {r["id"]: r for r in variant}
    if len(original) != len(baseline) or len(changed) != len(variant) or original.keys() != changed.keys():
        raise ValueError("Expected one matched row per source sample")
    pairs = [(r, changed[k]) for k, r in original.items()]
    if any(a["label"] != b["label"] or a["sha256"] != b["sha256"] for a,b in pairs):
        raise ValueError("Mismatched labels or source files")
    scored = [(a,b) for a,b in pairs if a["score"] is not None and b["score"] is not None]
    def correct(r):
        return int((r["score"] >= threshold) == r["label"])
    return dict(common_scored=len(scored),
                lost_scores=sum(a["score"] is not None and b["score"] is None for a,b in pairs),
                accuracy_change=divide(sum(correct(b)-correct(a) for a,b in scored), len(scored)),
                mean_absolute_score_change=divide(sum(abs(b["score"]-a["score"]) for a,b in scored),len(scored)),
                classification_changes=sum(a["classification"] != b["classification"] for a,b in pairs))


def run(mode, config, directory):
    output = directory/mode
    output.mkdir(parents=True,exist_ok=True)
    model = load(mode)
    rows = []
    for sample, digest, image in samples(config):
        for variant, transformed in variants(image):
            pred = predict(transformed, mode, model)
            rows.append(dict(id=sample["id"], source=sample["source"], method=sample["method"],
                             sha256=digest, variant=variant,label=sample["label"],
                             width=transformed.width,height=transformed.height,
                             score=pred["model_score"], classification=pred["classification"],
                             faces=pred["faces_detected"], box=pred["selected_face_bounding_box"]))
    with (output/"predictions.csv").open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    threshold=config["binary_threshold"]
    groups={v:[r for r in rows if r["variant"]==v] for v in dict.fromkeys(r["variant"] for r in rows)}
    measures={key:metrics(items,threshold) for key,items in groups.items()}
    report=dict(model=SPECS[mode]["id"],revision=SPECS[mode]["revision"], device=model.device,
                dataset=config["version"],thresholds=settings.thresholds(mode),variants=measures,
                paired_vs_baseline={k:paired(groups["baseline"],v,threshold)
                                    for k,v in groups.items() if k != "baseline"})
    (output/"metrics.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf8")
    plots(groups["baseline"],output,threshold,mode)
    lines=[f"# {mode.title()} · {config['version']}",config["selection"],config["limitations"],
           f"Binary metrics use scored inputs at {threshold}. Zero divisions for precision, recall and F1 use zero. Coverage includes all inputs. No face means abstention. Selective accuracy excludes abstentions. Preliminary cutoffs {settings.thresholds(mode)}.",
           "Each row below reuses the same sources. Variants are paired stress tests, never additional independent samples.",
           "|Variant|Scored / total|Accuracy|Precision|Recall|F1|AUC|FPR|FNR|Abstain|Coverage|Selective accuracy|\\n|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, m in measures.items():
        fields=("accuracy","precision","recall","f1","roc_auc","false_positive_rate","false_negative_rate","inconclusive_rate","coverage","selective_accuracy")
        values=["—" if m[k] is None else f"{m[k]:.3f}" for k in fields]
        lines[-1]+=f"\\n|{key}|{m['scored']} / {m['total']}|"+"|".join(values)+"|"
    (output/"evaluation_report.md").write_text("\\n\\n".join(lines).replace("\\n","\n")+"\n",encoding="utf8")
    print(mode,measures["baseline"],flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE/"results")
    args = parser.parse_args()
    config=json.loads((HERE/"evaluation_config.json").read_text(encoding="utf8"))
    random.seed(config["seed"])
    for mode in ("general","facial"):
        run(mode,config,args.output)
