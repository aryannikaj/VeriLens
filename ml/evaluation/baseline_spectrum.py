"""Measure the current general classifier on a balanced sample of the held-out split."""
from prepare_spectrum import cache, base, out, np, Image, csv
from app.detectors.image.model_loader import load
from app.detectors.image.detector import predict
data=np.load(cache/"spectrumTest.npz")
keys,files,y=data["keys"],data["files"],data["y"]
model=load("general")
with (out/"baseline.csv").open("w",newline="") as f:
    w=csv.writer(f)
    w.writerow(["sha256","label","score"])
    for i in np.concatenate([np.flatnonzero(y==label)[:100] for label in (0,1)]):
        with Image.open(base/files[i]) as image:
            r=predict(image.convert("RGB"),"general",model)
        w.writerow([keys[i],y[i],r["model_score"]])
        f.flush()
