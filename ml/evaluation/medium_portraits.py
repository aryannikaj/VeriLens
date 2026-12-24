"""Compare facial heads on unused medium-coverage thumbnails."""
import csv
import hashlib
import io
import random
import sys
import zipfile

import numpy as np
from PIL import Image
from sklearn.metrics import confusion_matrix, roc_auc_score
import portrait14 as p

confirm = "--confirm" in sys.argv
if confirm:
    p.blocks[:] = [894526532,954111678,995655505,1070387828,541844765]
seen = set()
for name in (["scores", "tight", "medium"] if confirm else ["scores", "tight"]):
    with (p.out/f"{name}.csv").open() as f:
        seen.update(r["sha256"] for r in csv.DictReader(f))

rows, faces = [], []
def sample(archive, entries, label):
    random.Random(1517).shuffle(entries)
    got = 0
    for item in entries:
        if item.file_size > 2000000 or not item.filename.lower().endswith((".jpg",".png",".jpeg")):
            continue
        raw = archive.read(item)
        key = hashlib.sha256(raw).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        with Image.open(io.BytesIO(raw)) as src:
            if max(src.size)>512:
                continue
            image=src.convert("RGB")
        count,box=p.locate(image)
        if count!=1 or not box:
            continue
        face=image.crop(box)
        ratio=face.width*face.height/(image.width*image.height)
        if .5<=ratio<.8:
            faces.append(face)
            rows.append([key,label,ratio,image.width,image.height])
            got+=1
        if got==50:
            break
    print(label,got,flush=True)
    assert got>0

with zipfile.ZipFile(p.data/"real_faces_celeba.zip") as z:
    sample(z,z.infolist(),0)
with zipfile.ZipFile(p.Sections()) as z:
    sample(z,[i for i in z.infolist() if any(start<=i.header_offset and
           i.header_offset+i.compress_size+512<start+5000000 for start in p.blocks)],1)

p.model=p.load("facial")
from app.detectors.image.detector import portrait_head
w,b=portrait_head()
y=np.array([r[1] for r in rows])
for quality in ([None] if confirm else [None,75,"equal"]):
    images=[]
    for face in faces:
        if quality:
            buf=io.BytesIO()
            if quality=="equal":
                face=face.resize((128,128),Image.Resampling.LANCZOS)
            face.save(buf,"JPEG",quality=75)
            face=Image.open(buf).convert("RGB")
        images.append(face)
    X=p.features(images)
    for scores in (X[:,0],1/(1+np.exp(-(X[:,1:]@w+b)))):
        for row,value in zip(rows,scores):
            row.append(float(value))
        decided=(scores<=.2)|(scores>=.8)
        print(quality,confusion_matrix(y,scores>=.5),roc_auc_score(y,scores),
              decided.sum(),((y==(scores>=.5))&decided).sum(),flush=True)
with (p.out/("confirm.csv" if confirm else "medium.csv")).open("w",newline="") as f:
    writer=csv.writer(f)
    writer.writerow(["sha256","label","coverage","width","height","old","portrait","jpeg_old","jpeg_portrait","equal_old","equal_portrait"][:len(rows[0])])
    writer.writerows(rows)
