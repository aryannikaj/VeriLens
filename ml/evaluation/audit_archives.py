"""Stream the supplied archives. Keep raw files local and never extract paths."""
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import csv

root = Path(__file__).resolve().parents[2]
data = root/"ml/datasets"
local = root/".local"
local.mkdir(exist_ok=True)
images = defaultdict(list)
counts = Counter()
with ZipFile(data/"Deepfake and real images.zip") as z:
    for item in z.infolist():
        if not item.filename.lower().endswith(".jpg") or item.file_size > 10*1024**2:
            continue
        raw = z.read(item)
        _,split,label,_ = item.filename.split("/")
        counts[split+"/"+label] += 1
        images[hashlib.sha256(raw).hexdigest()].append((split,label,item.filename))
stats = dict(counts=dict(counts), unique=len(images),
             cross_split=sum(len({r[0] for r in group})>1 for group in images.values()),
             conflicting=sum(len({r[1] for r in group})>1 for group in images.values()))
with (local/"unique_images.csv").open("w",newline="") as f:
    writer=csv.writer(f)
    for digest,group in images.items():
        if len(group)==1:
            writer.writerow([digest,*group[0]])
print(stats,flush=True)
with ZipFile(data/"DEEP-VOICE.zip") as z:
    if sum(i.file_size for i in z.infolist())>6_000_000_000:
        raise ValueError("Audio archive larger than expected")
    bad=z.testzip()
    if bad is not None:
        raise ValueError(bad)
    stats["audio_counts"]=dict(Counter(i.filename.split("/")[-2] for i in z.infolist()
                                      if i.filename.endswith(".wav")))
(local/"archive_audit.json").write_text(json.dumps(stats,indent=2))
