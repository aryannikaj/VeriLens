"""Small local comparison on the supplied cropped image archive."""
import csv, io, json, random, zipfile
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, roc_auc_score
import portrait14 as p
from app.detectors.image.detector import use_portrait_head, portrait_head

out=p.root/"ml/evaluation/kaggle"
out.mkdir(exist_ok=True)
with (p.data/"unique_images.csv").open() as f:
    pool=list(csv.reader(f))
p.model=p.load("facial")
w,b=portrait_head()
stats={}
with zipfile.ZipFile(p.root/"ml/datasets/Deepfake and real images.zip") as z:
    for split,n in [("Train",100),("Validation",40),("Test",60)]:
        faces,rows=[],[]
        for label in ("Real","Fake"):
            subset=[r for r in pool if r[1:3]==[split,label]]
            random.Random(1616).shuffle(subset)
            for key,_,_,name in subset[:n]:
                with Image.open(io.BytesIO(z.read(name))) as src:
                    if src.size!=(256,256): raise ValueError(src.size)
                    image=src.convert("RGB")
                count,box=p.locate(image)
                rows.append([key,int(label=="Fake"),count,bool(box),use_portrait_head(image,count,box)])
                if box:
                    faces.append(image.crop(box))
        valid=[r for r in rows if r[3]]
        print(split,len(valid),flush=True)
        x=p.features(faces)
        y=np.array([r[1] for r in valid])
        old=np.where([r[4] for r in valid],1/(1+np.exp(-(x[:,1:]@w+b))),x[:,0])
        if split=="Train":
            clf=LogisticRegression(C=.1,max_iter=1000,class_weight="balanced").fit(x[:,1:],y)
            np.savez(p.data/"face16.npz",weight=clf.coef_[0],bias=clf.intercept_)
        candidate=clf.predict_proba(x[:,1:])[:,1]
        for r,a,c in zip(valid,old,candidate):
            r.extend([float(a),float(c)])
        with (out/f"{split}.csv").open("w",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["sha256","label","faces","usable","portrait14","baseline","candidate"])
            writer.writerows(rows)
        if split!="Train":
            for k,score in [("current",old),("candidate",candidate)]:
                decided=(score<=.2)|(score>=.8)
                stats[split+k]=dict(total=len(rows),matrix=confusion_matrix(y,score>=.5).tolist(),
                    auc=roc_auc_score(y,score),decisions=int(decided.sum()),
                    correct=int((decided&((score>=.5)==y)).sum()))
                print(k,stats[split+k],flush=True)
            (out/"faces.json").write_text(json.dumps(stats,indent=2))

