"""Fit a small, regularized ensemble on frozen image features. No networking."""

import csv
import json
from hashlib import sha256
from pathlib import Path

from extract_openfake import CACHE, VIEWS, path_for, read, np, model_loader, SMOGY_REV
from fetch_openfake import REV, SMOGY, MANIFEST
import cv2
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score

OUT = Path(__file__).with_name("openfake")
MODELS = ("sdxl", "smogy", "general")
BLOCKS = {
    "logits": ("margins",),
    "swin": ("sdxl", "smogy"),
    "vision": ("sdxl", "smogy", "general"),
    "hybrid": ("sdxl", "smogy", "general", "freq"),
    "vision_logits": ("sdxl", "smogy", "general", "margins"),
    "hybrid_logits": ("sdxl", "smogy", "general", "freq", "margins"),
}


def audit(rows):
    # Check whole source images before assigning all their views to one split.
    prints = []
    if len(set(r["sha256"] for r in rows)) != len(rows):
        raise ValueError("Duplicate file")
    for r in rows:
        raw = (CACHE / r["id"]).read_bytes()
        if sha256(raw).hexdigest() != r["sha256"]:
            raise ValueError("Input changed")
        gray = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_REDUCED_GRAYSCALE_8)
        spectrum = cv2.dct(cv2.resize(gray, (32, 32)).astype(np.float32))[:8, :8]
        fingerprint = spectrum > np.median(spectrum)
        for prior, other in zip(prints, rows):
            if np.count_nonzero(prior != fingerprint) <= 6:
                raise ValueError(f"Check similar images {other['id']}, {r['id']}")
        prints.append(fingerprint)


def load_blocks(rows):
    blocks = {}
    margins = []
    for name in MODELS:
        features, scores, freq = [], [], []
        for r in rows:
            with np.load(path_for(r, name), allow_pickle=False) as file:
                features.append(file["features"])
                scores.append(file["margin"])
                if name == "sdxl":
                    freq.append(file["freq"])
        blocks[name] = np.vstack(features)
        margins.append(np.concatenate(scores))
        if freq:
            blocks["freq"] = np.vstack(freq)
    blocks["margins"] = np.column_stack(margins)
    return blocks


def transform(x, mean, std, scale):
    return np.clip((x - mean) / std, -5, 5) * scale


def fit(blocks, y, train, val):
    # Normalize each feature using training data only. Balance feature groups
    # by dimension so a large embedding cannot drown out the three margins.
    if (train & val).any() or not (train | val).all():
        raise ValueError("Use disjoint training and validation rows only")
    best, trials = None, []
    for variant, keys in BLOCKS.items():
        x = np.hstack([blocks[k] for k in keys]).astype(np.float64)
        mean = x[train].mean(0)
        std = np.maximum(x[train].std(0), 1e-5)
        scale = np.concatenate(
            [np.full(blocks[k].shape[1], blocks[k].shape[1] ** -0.5) for k in keys]
        )
        z = transform(x, mean, std, scale)
        for c in (0.1, 1.0, 10.0, 100.0):
            classifier = LogisticRegression(
                C=c, max_iter=1000, class_weight="balanced", tol=1e-7
            ).fit(z[train], y[train])
            score = classifier.predict_proba(z[val])[:, 1]
            loss = float(log_loss(y[val], score))
            trials.append(dict(variant=variant, C=c, validation_loss=loss))
            if best is None or loss < best[0]:
                best = loss, dict(
                    variant=variant,
                    mean=mean,
                    std=std,
                    scale=scale,
                    weight=classifier.coef_[0],
                    bias=classifier.intercept_[0],
                    C=c,
                )
    return best[1], trials


def predict(blocks, head):
    x = np.hstack([blocks[k] for k in BLOCKS[str(head["variant"])]])
    z = transform(x, head["mean"], head["std"], head["scale"])
    return expit(z @ head["weight"] + head["bias"])


def decisions(scores, second=None):
    # -1 = inconclusive. Reproduce the live large-image disagreement rule.
    label = np.where(scores >= 0.90, 1, np.where(scores <= 0.25, 0, -1))
    if second is not None:
        conflict = ((label == 1) & (second <= 0.25)) | ((label == 0) & (second >= 0.90))
        label[conflict] = -1
    return label


def metrics(y, score, outcome):
    positive = score >= 0.5
    tp, fp = (int(np.sum(positive & (y == k))) for k in (1, 0))
    tn, fn = (int(np.sum(~positive & (y == k))) for k in (0, 1))

    def ratio(num, den):
        return num / den if den else None

    decided = outcome != -1
    return dict(
        n=len(y),
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        accuracy=(tp + tn) / len(y),
        fpr=ratio(fp, fp + tn),
        fnr=ratio(fn, fn + tp),
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        auc=float(roc_auc_score(y, score)) if len(np.unique(y)) == 2 else None,
        coverage=float(decided.mean()),
        inconclusive=int(sum(~decided)),
        flagged_real=int(sum((outcome == 1) & (y == 0))),
        missed_synthetic=int(sum((outcome == 0) & (y == 1))),
        correct_decisions=int(sum(outcome == y)),
    )


def summarize(rows, blocks, head):
    scores = dict(zip(MODELS, expit(blocks["margins"]).T))
    scores["ensemble"] = predict(blocks, head)
    labels = {
        name: decisions(x, scores["general"] if name == "sdxl" else None)
        for name, x in scores.items()
    }
    records = [(r, v) for r in rows for v in VIEWS]
    y = np.array([r["label"] for r, v in records])
    summary = {}
    for split in ("validation", "test", "phone_test"):
        for view in VIEWS:
            mask = np.array([r["split"] == split and v == view for r, v in records])
            summary[f"{split}_{view}"] = {
                name: metrics(y[mask], x[mask], labels[name][mask]) for name, x in scores.items()
            }
    with (OUT / "predictions.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["id", "split", "label", "view", *scores, *[k + "_decision" for k in scores]]
        )
        for i, (r, v) in enumerate(records):
            if r["split"] != "train":
                writer.writerow(
                    [
                        r["id"],
                        r["split"],
                        y[i],
                        v,
                        *[x[i] for x in scores.values()],
                        *[x[i] for x in labels.values()],
                    ]
                )
    return summary


def regressions(report):
    """Predeclared guardrails for replacing the large-image path."""
    failures = []
    for view in VIEWS:
        group = report[f"test_{view}"]
        baseline, candidate = group["sdxl"], group["ensemble"]
        if candidate["accuracy"] < baseline["accuracy"] or (
            view == "original" and candidate["accuracy"] == baseline["accuracy"]
        ):
            failures.append(view + ": insufficient binary accuracy")
        if candidate["flagged_real"] > baseline["flagged_real"]:
            failures.append(view + ": more real photos flagged")
        if candidate["missed_synthetic"] > baseline["missed_synthetic"]:
            failures.append(view + ": more generated images called real")
        if candidate["correct_decisions"] < baseline["correct_decisions"]:
            failures.append(view + ": fewer correct decisions")
        phones = report[f"phone_test_{view}"]
        if phones["ensemble"]["flagged_real"] > phones["sdxl"]["flagged_real"]:
            failures.append(view + ": more phone photos flagged")
    return failures


def main():
    rows = [r for split in ("train", "validation", "test", "phones") for r in read(split)]
    audit(rows)
    OUT.mkdir(exist_ok=True)
    if json.loads(MANIFEST.read_text(encoding="utf8")) != rows:
        raise ValueError("Sources changed. Use the original sample manifest.")
    dev = [r for r in rows if r["split"] in ("train", "validation")]
    labels = np.repeat([r["label"] for r in dev], len(VIEWS))
    train = np.repeat([r["split"] == "train" for r in dev], len(VIEWS))
    head, trials = fit(load_blocks(dev), labels, train, ~train)
    checkpoint = OUT / "ensemble.npz"
    np.savez_compressed(checkpoint, **head)
    print("Selected", head["variant"], head["C"], flush=True)
    held = [r for r in rows if r["split"] != "train"]
    with np.load(checkpoint, allow_pickle=False) as saved:
        report = summarize(held, load_blocks(held), saved)
    models = {
        name: {k: model_loader.SPECS[name][k] for k in ("id", "revision")}
        for name in ("general", "sdxl")
    }
    models["smogy"] = dict(id=SMOGY, revision=SMOGY_REV)
    result = dict(
        dataset_revision=REV,
        models=models,
        selected=head["variant"],
        C=head["C"],
        sha256=sha256(checkpoint.read_bytes()).hexdigest(),
        trials=trials,
        metrics=report,
        regressions=regressions(report),
    )
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2))
    for key, scores in report.items():
        print(
            key,
            [
                (
                    name,
                    round(value["accuracy"], 3),
                    value["flagged_real"],
                    value["missed_synthetic"],
                    value["inconclusive"],
                )
                for name, value in scores.items()
            ],
        )


if __name__ == "__main__":
    main()
