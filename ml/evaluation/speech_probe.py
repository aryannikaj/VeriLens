"""Offline paired speaker-disjoint experiment on the supplied DEEP-VOICE archive."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import wave
import zipfile

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, roc_auc_score

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "backend"))
from app.detectors.audio import model
from app.preprocessing import audio

out = root / "ml/evaluation/kaggle"
out.mkdir(exist_ok=True)
names = "biden linus margot musk obama ryan taylor trump".split()
starts = (12, 26, 42, 60)


def excerpts():
    with zipfile.ZipFile(root/"ml/datasets/DEEP-VOICE.zip") as z, tempfile.TemporaryDirectory() as temp:
        lookup = {s.lower():s for s in z.namelist()}
        for i, speaker in enumerate(names):
            for label, key in enumerate([f"real/{speaker}-original", f"fake/{speaker}-to-{names[i^1]}"]):
                with z.open(lookup[f"kaggle/audio/{key}.wav"]) as stream, wave.open(stream) as src:
                    rate = src.getframerate()
                    assert rate <= 192000 and src.getnchannels() <= 8
                    path = Path(temp)/"sample.wav"
                    for start in starts:
                        src.setpos(rate*start)
                        with wave.open(str(path), "wb") as dest:
                            dest.setparams(src.getparams())
                            dest.writeframes(src.readframes(rate*4))
                        samples = audio.decode(path,16000,audio.probe(path))
                        assert len(samples)==64000
                        audio.segments(samples,16000)
                        yield (i//2,key,label,start), samples


def encode(samples, bundle):
    processor, classifier, positive = bundle
    with torch.inference_mode():
        inputs=processor(samples,sampling_rate=16000,return_tensors="pt")
        result=classifier(**inputs,output_hidden_states=True)
        features=model.conversion_features(result.hidden_states)
        return result.logits.softmax(-1)[:,positive].numpy(),features.numpy()


def main():
    bundle=model.load()
    rng=np.random.default_rng(1617)
    rows, values=[], []
    for row, samples in excerpts():
        noise=rng.normal(size=len(samples)).astype(np.float32)*samples.std()/10
        values.append(encode([samples,samples+noise],bundle))
        rows.append(row)
        if len(rows)%8==0:
            print(len(rows),flush=True)
    base=np.stack([v[0] for v in values])
    X=np.stack([v[1] for v in values])
    groups=np.array([r[0] for r in rows])
    y=np.array([r[2] for r in rows])
    scores=np.empty_like(base)
    clf=LogisticRegression(C=.1,max_iter=1000)
    for fold in range(4):
        test=groups==fold
        clf.fit(X[~test,0],y[~test])
        for i in range(2):
            scores[test,i]=clf.predict_proba(X[test,i])[:,1]
    stats={}
    for k,p in zip(["base","base_noise","probe","probe_noise"],[*base.T,*scores.T]):
        stats[k]=dict(matrix=confusion_matrix(y,p>=.5).tolist(),auc=float(roc_auc_score(y,p)),
                      correct_per_pair=[int(((p[groups==i]>=.5)==y[groups==i]).sum()) for i in range(4)])
    print(stats,flush=True)
    (out/"speech_probe.json").write_text(json.dumps(stats,indent=2))
    with (out/"speech_probe.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["fold","recording","label","start_s",*stats])
        for row,a,b in zip(rows,base,scores):
            writer.writerow([*row,*a,*b])
    clf.fit(X[:,0],y)
    np.savez(root/".local/speech_probe.npz",weight=clf.coef_[0],bias=clf.intercept_)


if __name__=="__main__":
    main()
