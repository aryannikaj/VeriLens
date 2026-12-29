"""Run from repo root. Reuses unique_images.csv from audit_archives.py."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, io, sys, random
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/"backend"))
from app.detectors.image.portrait_spectrum import features
base = root/"ml/datasets/Deepfake and real images"
cache = root/".local"
out = root/"ml/evaluation/spectrum"
out.mkdir(exist_ok=True)


def read(row):
    key, label, path = row
    raw = (base/path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != key:
        raise ValueError(path)
    with Image.open(io.BytesIO(raw)) as image:
        rgb = np.asarray(image.convert("RGB"))
    return features(rgb), hashlib.sha256(rgb.tobytes()).hexdigest()


def prepare():
    paths = {str(p.relative_to(base).as_posix()) for p in (base/"Dataset").glob("*/*/*.jpg")}
    with (cache/"unique_images.csv").open() as f:
        rows = [(key,int(label=="Fake"),path) for key,split,label,path in csv.reader(f) if path in paths]
    # Keep previously examined pilot test portraits outside the new comparison.
    with (root/"ml/evaluation/kaggle/Test.csv").open() as f:
        prior = {r["sha256"] for r in csv.DictReader(f)}
    seen = set()
    for split in ["Test","Train"]:
        groups = [[r for r in rows if r[1]==y and r[2].startswith("Dataset/"+split+"/") and r[0] not in prior] for y in [0,1]]
        print(split, list(map(len,groups)), flush=True)
        rng=random.Random(197)
        for g in groups: rng.shuffle(g)
        items = [r for pair in zip(*groups) for r in pair] if split=="Train" else sum(groups,[])
        rng.shuffle(items)
        data, keys, labels, files = [],[],[],[]
        with ThreadPoolExecutor(5) as pool:
            for start in range(0,len(items),500):
                batch=items[start:start+500]
                for (key,y,path),(x,pixel_hash) in zip(batch,pool.map(read,batch)):
                    if pixel_hash in seen: continue
                    seen.add(pixel_hash)
                    data.append(x)
                    keys.append(key)
                    labels.append(y)
                    files.append(path)
                if start%2500==0: print(split,len(data),flush=True)
        np.savez(cache/("spectrum"+split+".npz"),x=np.array(data),y=labels,keys=keys,files=files)


if __name__=="__main__":
    prepare()
