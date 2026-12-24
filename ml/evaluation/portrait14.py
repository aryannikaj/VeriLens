"""Research-only face probe. Run from repository root with the local backend venv."""
import csv, hashlib, io, json, random, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, roc_auc_score

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "backend"))
from app.detectors.image.model_loader import load
from app.detectors.image.face_locator import locate

data = root / ".local"
out = Path(__file__).parent / "portrait14"
out.mkdir(exist_ok=True)
blocks = [10000000,357930217,848809622,932016801,1114536233]


class Sections:
    def __init__(self):
        self.pos = 0

    def seekable(self):
        return True

    def seek(self, offset, whence=0):
        self.pos = [0,self.pos,1154264805][whence]+offset
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        for start in [1149900000,*blocks]:
            if start <= self.pos < start+5000000:
                with (data / ("tail14" if start==1149900000 else f"block{start}")).open("rb") as f:
                    f.seek(self.pos-start)
                    result=f.read(n)
                    self.pos+=len(result)
                    return result
        raise ValueError(self.pos)


def sample(z, items, count, label, group):
    random.Random(1400+group).shuffle(items)
    got = 0
    for item in items:
        if item.file_size > 2000000 or not item.filename.lower().endswith((".jpg",".png",".jpeg")):
            continue
        raw = z.read(item)
        digest = hashlib.sha256(raw).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        with Image.open(io.BytesIO(raw)) as im:
            if max(im.size)>4096:
                continue
            image = im.convert("RGB")
        _, box = locate(image)
        if not box:
            continue
        split = "train" if got < count*2//3 else "test"
        faces.append(image.crop(box))
        records.append([digest,group,label,split])
        got += 1
        if got == count:
            break
    print(group,got,flush=True)
    assert got == count


def features(images):
    result = []
    with torch.inference_mode():
        for i in range(0,len(images),8):
            pixels = model.processor(images=images[i:i+8],return_tensors="pt").pixel_values
            pred = model.model(pixel_values=pixels,output_hidden_states=True)
            result.append(torch.cat([pred.logits.softmax(-1)[:,model.positive,None],
                pred.hidden_states[6][:,1:].mean(1),pred.hidden_states[-1][:,0]],1).numpy())
    return np.concatenate(result)


if __name__ == "__main__":
    seen, faces, records = set(), [], []
    with zipfile.ZipFile(data/"real_faces_celeba.zip") as z:
        sample(z,z.infolist(),150,0,0)
    # Read only complete entries using the verified central directory offsets.
    with zipfile.ZipFile(Sections()) as z:
        for group,start in enumerate(blocks,1):
            sample(z,[i for i in z.infolist() if start<=i.header_offset and
                      i.header_offset+i.compress_size+512<start+5000000],30,1,group)
    model = load("facial")
    X = features(faces)
    train = np.array([r[3]=="train" for r in records])
    y = np.array([r[2] for r in records])
    clf = LogisticRegression(C=.1,max_iter=1000).fit(X[train,1:],y[train])
    np.savez(data/"portrait14.npz",weight=clf.coef_[0],bias=clf.intercept_)
    results = {}
    for name in ["original","jpeg75"]:
        test = X[~train]
        if name=="jpeg75":
            images=[]
            for face,t in zip(faces,train):
                if t: continue
                buf=io.BytesIO()
                face.save(buf,"JPEG",quality=75)
                images.append(Image.open(buf).convert("RGB"))
            test=features(images)
        for key,p in [("old",test[:,0]),("probe",clf.predict_proba(test[:,1:])[:,1])]:
            results[name+"_"+key]=dict(matrix=confusion_matrix(y[~train],p>=.5).tolist(),
                auc=float(roc_auc_score(y[~train],p)))
            for row,v in zip([r for r in records if r[3]=="test"],p):
                row.append(float(v))
        print(results,flush=True)
    with (out/"scores.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["sha256","group","label","split",*results])
        w.writerows(records)
    (out/"metrics.json").write_text(json.dumps(results,indent=2))
