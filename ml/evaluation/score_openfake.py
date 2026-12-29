"""Compare pilot scores in memory without saving the image, its name or its features."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from extract_openfake import decode, extract, frequency, load, np
from train_openfake import MODELS, OUT, decisions, expit, predict


def evaluate(image, bundles, head):
    if min(image.size) < 224 or max(image.size) <= 256:
        raise ValueError("Pilot supports the large whole-image path only")
    blocks = {"freq": frequency([image])}
    margins = []
    for name, bundle in bundles.items():
        margin, blocks[name] = extract(bundle, [image])
        margins.append(margin)
    blocks["margins"] = np.column_stack(margins)
    scores = dict(zip(MODELS, expit(blocks["margins"]).T))
    scores["ensemble"] = predict(blocks, head)
    report = {}
    for name, score in scores.items():
        decision = decisions(score, scores["general"] if name == "sdxl" else None)
        report[name] = dict(score=float(score[0]), decision=int(decision[0]))
    return report


def compare(paths, legacy=False):
    import torch

    checkpoint = OUT / "ensemble.npz"
    if (
        sha256(checkpoint.read_bytes()).hexdigest()
        != json.loads((OUT / "metrics.json").read_text())["sha256"]
    ):
        raise ValueError("Candidate weights changed")
    torch.set_num_threads(4)
    bundles = {name: load(name) for name in MODELS}
    with np.load(checkpoint, allow_pickle=False) as head, torch.inference_mode():
        for index, path in enumerate(paths, 1):
            size = path.stat().st_size
            if not 0 < size <= 10 * 1024**2:
                raise ValueError("Expected a nonempty file up to 10 MB")
            with path.open("rb") as stream:
                image, _ = decode(stream, size)
            with image:
                print(index, json.dumps(evaluate(image, bundles, head)), flush=True)
        if legacy:
            from general_compare import inputs
            from app.detectors.image.whole_image import select_model

            rows = []
            for key, label, image in inputs():
                if select_model(image, None) == "sdxl":
                    rows.append(dict(id=key, label=label, scores=evaluate(image, bundles, head)))
            if len(rows) != 9:
                raise ValueError("Unexpected legacy sample count")
            (OUT / "legacy.json").write_text(json.dumps(rows, indent=2))
            for model in (*MODELS, "ensemble"):
                correct = sum((r["scores"][model]["score"] >= 0.5) == r["label"] for r in rows)
                print("Legacy", model, correct, "/", len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--legacy", action="store_true", help="Also check large public pilot fixtures"
    )
    parser.add_argument("paths", type=Path, nargs="*")
    args = parser.parse_args()
    if not args.paths and not args.legacy:
        parser.error("Supply an image path or --legacy")
    compare(args.paths, args.legacy)
