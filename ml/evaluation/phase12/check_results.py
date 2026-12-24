"""Offline cross-check of the fixed pilot exports without loading models."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
manifest = json.loads((HERE.parent / "image/evaluation_config.json").read_text(encoding="utf8"))
samples = {s["id"]: s for s in manifest["samples"]}
assert len(samples) == len(manifest["samples"]) == 8
for mode in ("general", "facial"):
    report = json.loads((HERE / mode / "metrics.json").read_text(encoding="utf8"))
    with (HERE / mode / "predictions.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 48 and report["dataset"] == manifest["version"]
    assert len(report["variants"]) == 6
    for variant, metrics in report["variants"].items():
        group = [r for r in rows if r["variant"] == variant]
        assert len(group) == 8 and {r["id"] for r in group} == set(samples)
        matrix = [[0, 0], [0, 0]]
        scores = [[], []]
        for row in group:
            sample = samples[row["id"]]
            path = HERE.parents[1] / "datasets/image" / sample["file"]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
            label = int(row["label"])
            assert label == sample["label"]
            if not row["score"]:
                assert row["classification"] == "inconclusive"
                continue
            value = float(row["score"])
            assert 0 <= value <= 1
            scores[label].append(value)
            matrix[label][int(value >= manifest["binary_threshold"])] += 1
        assert matrix == metrics["confusion_matrix"]
        assert metrics["coverage"] == sum(r["classification"] != "inconclusive" for r in group) / 8
        wins = [int(p > n) + 0.5 * (p == n) for p in scores[1] for n in scores[0]]
        assert abs(metrics["roc_auc"] - sum(wins) / len(wins)) < 1e-12
        if variant != "baseline":
            base = {r["id"]: r for r in rows if r["variant"] == "baseline"}
            changes = sum(r["classification"] != base[r["id"]]["classification"] for r in group)
            assert changes == report["paired_vs_baseline"][variant]["classification_changes"]
    print(mode, len(rows), "predictions verified")
