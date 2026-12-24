"""Separate post-selection check for the tight-crop rule."""
import portrait14 as p
import numpy as np
import csv
import zipfile
from PIL import Image
import io
import hashlib
import random
from sklearn.metrics import confusion_matrix, roc_auc_score

with (p.out/"scores.csv").open() as f:
    seen={r["sha256"] for r in csv.DictReader(f)}
faces, rows=[], []
def take(z,items,n,label):
    random.Random(1411).shuffle(items)
    for item in items:
        if item.file_size>2000000 or not item.filename.lower().endswith((".jpg",".png",".jpeg")):
            continue
        raw=z.read(item)
        key=hashlib.sha256(raw).hexdigest()
        if key in seen: continue
        seen.add(key)
        with Image.open(io.BytesIO(raw)) as im:
            if max(im.size)>4096: continue
            image=im.convert("RGB")
        count,box=p.locate(image)
        if count!=1 or not box: continue
        crop=image.crop(box)
        if crop.width*crop.height < .8*image.width*image.height: continue
        faces.append(crop)
        rows.append([key,label])
        n-=1
        if not n: break
    print(len(rows),flush=True)
    assert not n

with zipfile.ZipFile(p.data/"real_faces_celeba.zip") as z:
    take(z,z.infolist(),50,0)
with zipfile.ZipFile(p.Sections()) as z:
    take(z,[i for i in z.infolist() if any(start<=i.header_offset and
            i.header_offset+i.compress_size+512<start+5000000 for start in p.blocks)],50,1)
p.model=p.load("facial")
X=p.features(faces)
a=np.load(p.data/"portrait14.npz")
new=1/(1+np.exp(-(X[:,1:]@a["weight"]+a["bias"])))
with (p.out/"tight.csv").open("w",newline="") as f:
    w=csv.writer(f)
    w.writerow(["sha256","label","baseline","portrait"])
    for r,v,u in zip(rows,X[:,0],new): w.writerow([*r,v,u])
y=[r[1] for r in rows]
for v in (X[:,0],new):
    print(confusion_matrix(y,v>=.5),roc_auc_score(y,v))
