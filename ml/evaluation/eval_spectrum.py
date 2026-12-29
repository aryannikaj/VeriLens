"""One held-out evaluation and a paired JPEG robustness check."""
from prepare_spectrum import base, cache, out, features, Image, io, csv, np
from app.detectors.image.portrait_spectrum import probabilities
from sklearn.metrics import confusion_matrix, roc_auc_score, precision_score, recall_score, f1_score
import json
from train_portrait_cnn import infer, network, pixels, thumbnail, load_file, torch


def metrics(y, score):
    pred=score>=.5
    tn,fp,fn,tp=confusion_matrix(y,pred).ravel()
    decided=(score<=.25)|(score>=.9)
    return dict(count=len(score),matrix=[[int(tn),int(fp)],[int(fn),int(tp)]],
                accuracy=float((pred==y).mean()),precision=float(precision_score(y,pred)),
                recall=float(recall_score(y,pred)),f1=float(f1_score(y,pred)),
                fpr=float(fp/(fp+tn)),auc=float(roc_auc_score(y,score)),
                coverage=float(decided.mean()),errors_at_app_cutoffs=int(((pred!=y)&decided).sum()))


data=np.load(cache/"spectrumTest.npz")
keys,files,y=data["keys"],data["files"],data["y"]
with np.load(cache/"spectrum.npz",allow_pickle=False) as f:
    params=dict(f)
score=probabilities(data["x"],params)
validation=json.loads((out/"blend.json").read_text())
weight=float(max(validation,key=validation.get))
if weight:
    net=network()
    net.load_state_dict(load_file(str(cache/"portrait_cnn.safetensors")))
    score=(1-weight)*score+weight*infer(net,pixels(files))
with (out/"baseline.csv").open() as f:
    rows=list(csv.DictReader(f))
indices={key:i for i,key in enumerate(keys)}
idx=np.array([indices[r["sha256"]] for r in rows])
assert len(idx)==200 and np.all(y[idx]==[int(r["label"]) for r in rows])
baseline=np.array([float(r["score"]) for r in rows])
recompressed=[]
thumbs=[]
for i in idx:
    buf=io.BytesIO()
    with Image.open(base/files[i]) as image:
        image.convert("RGB").save(buf,"JPEG",quality=75)
    with Image.open(buf) as jpeg:
        rgb=jpeg.convert("RGB")
        recompressed.append(features(np.asarray(rgb)))
        thumbs.append(thumbnail(rgb))
robust=probabilities(np.stack(recompressed),params)
if weight:
    images=torch.from_numpy(np.stack(thumbs)).permute(0,3,1,2).float()/127.5-1
    robust=(1-weight)*robust+weight*infer(net,images)
results=dict(test=metrics(y,score),matched_baseline=metrics(y[idx],baseline),
             matched_new=metrics(y[idx],score[idx]),jpeg75=metrics(y[idx],robust))
print(results)
(out/"metrics.json").write_text(json.dumps(results,indent=2))
with (out/"predictions.csv").open("w",newline="") as f:
    writer=csv.writer(f)
    writer.writerow(["sha256","label","score","jpeg75"])
    lookup=dict(zip(idx,robust))
    writer.writerows((k,y[i],score[i],lookup.get(i)) for i,k in enumerate(keys))
