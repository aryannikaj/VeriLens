"""Measure the fixed optional disagreement rule on fresh images only."""

import csv
import json
from hashlib import sha256

from train_openfake import (
    OUT,
    audit,
    read,
    load_blocks,
    predict,
    decisions,
    metrics,
    expit,
    np,
    VIEWS,
)


if __name__ == "__main__":
    original = json.loads((OUT / "samples.json").read_text())
    rows = read("confirm")
    audit(original + rows)
    if len(rows) != 64 or sum(r["label"] for r in rows) != 32:
        raise ValueError("Expected 32 samples per class")
    file = OUT / "ensemble.npz"
    if (
        sha256(file.read_bytes()).hexdigest()
        != json.loads((OUT / "metrics.json").read_text())["sha256"]
    ):
        raise ValueError("Review weights changed")
    blocks = load_blocks(rows)
    sdxl, smogy, siglip = expit(blocks["margins"]).T
    with np.load(file, allow_pickle=False) as head:
        score = predict(blocks, head)
    prior = decisions(sdxl, siglip)
    opinion = decisions(score)
    reviewed = np.where(
        ((prior == 1) & (opinion == 0)) | ((prior == 0) & (opinion == 1)), -1, prior
    )
    y = np.repeat([r["label"] for r in rows], len(VIEWS))
    result = {}
    for j, view in enumerate(VIEWS):
        m = slice(j, None, len(VIEWS))
        result[view] = dict(
            standard=metrics(y[m], sdxl[m], prior[m]),
            reviewed=metrics(y[m], sdxl[m], reviewed[m]),
            ensemble_only=metrics(y[m], score[m], opinion[m]),
        )
        for name, data in result[view].items():
            print(
                view,
                name,
                *(
                    data[k]
                    for k in (
                        "accuracy",
                        "correct_decisions",
                        "flagged_real",
                        "missed_synthetic",
                        "inconclusive",
                    )
                )
            )
    (OUT / "confirmation.json").write_text(json.dumps(dict(samples=rows, metrics=result), indent=2))
    with (OUT / "confirmation.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["id", "label", "view", "sdxl", "smogy", "siglip", "ensemble", "standard", "reviewed"]
        )
        for i, (row, view) in enumerate((r, v) for r in rows for v in VIEWS):
            writer.writerow(
                [
                    row["id"],
                    y[i],
                    view,
                    sdxl[i],
                    smogy[i],
                    siglip[i],
                    score[i],
                    prior[i],
                    reviewed[i],
                ]
            )
