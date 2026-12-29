"""Fit one frozen-feature video probe. Run after video_features.py."""
from pathlib import Path
import json
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, roc_auc_score

root = Path(__file__).resolve().parents[2]
folder = root / ".local/videoPilot"
out = Path(__file__).with_name("video_pilot_yunet")
out.mkdir(exist_ok=True)
train, test = {}, {}
ids = [set(), set()]
manifest = json.loads(Path(__file__).with_name("video_sources.json").read_text())
for source in manifest["paths"]:
    file = folder / Path(source).with_suffix(".yunet.npy").name
    people = list(map(int, file.stem.split("__")[0].split("_")))
    holdout = people[0] > 4
    ids[holdout].update(people)
    (test if holdout else train)[file.stem.removesuffix(".yunet")] = (int(len(people)==2), np.load(file))
assert ids[0].isdisjoint(ids[1])
assert len(train)==32 and len(test)==18

# Give each usable clip equal weight even when some sampled faces were skipped.
rows = [(label, x) for label,x in train.values() if len(x)]
features = np.concatenate([x[:,1:] for _,x in rows])
labels = np.concatenate([np.full(len(x),y) for y,x in rows])
weights = np.concatenate([np.full(len(x),10/len(x)) for _,x in rows])
model = LogisticRegression(C=.01, max_iter=1000).fit(features, labels, sample_weight=weights)
np.savez(out/"video_yunet.npz", weight=model.coef_[0].astype("float32"), bias=model.intercept_[0])
result = {"training_clips":len(rows), "training_frames":len(labels), "scores":[]}
for name,(label,x) in test.items():
    entry = dict(clip=name, label=label, usable=len(x))
    if len(x):
        entry.update(original=float(x[:,0].mean()), probe=float(model.predict_proba(x[:,1:])[:,1].mean()))
    result["scores"].append(entry)
for key in ("original","probe"):
    y,s = np.array([(r["label"],r[key]) for r in result["scores"] if key in r]).T
    result[key] = dict(matrix=confusion_matrix(y,s>=.5).tolist(),auc=roc_auc_score(y,s))
    print(key,result[key])
(out/"results.json").write_text(json.dumps(result,indent=2))
