"""One real and one converted excerpt per source. No training."""
import csv, sys, tempfile, wave, zipfile
from pathlib import Path
import torch
from sklearn.metrics import confusion_matrix, roc_auc_score

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/"backend"))
from app.preprocessing import audio
from app.detectors.audio import model

torch.set_num_threads(2)
bundle=model.load()
rows=[]
with zipfile.ZipFile(root/"ml/datasets/DEEP-VOICE.zip") as z, tempfile.TemporaryDirectory() as tmp:
    paths={s.lower():s for s in z.namelist() if s.endswith(".wav")}
    names=sorted(Path(s).stem.split("-")[0] for s in paths if "/real/" in s)
    for speaker,target in zip(names,names[1:]+names[:1]):
        for label,part in enumerate([f"real/{speaker}-original",f"fake/{speaker}-to-{target}"]):
            path=Path(tmp)/"excerpt.wav"
            with z.open(paths[f"kaggle/audio/{part}.wav"]) as stream, wave.open(stream) as wav:
                rate=wav.getframerate()
                assert rate<=192000 and wav.getnchannels()<=8
                wav.setpos(5*rate)
                with wave.open(str(path),"wb") as dest:
                    dest.setparams(wav.getparams())
                    dest.writeframes(wav.readframes(rate*5))
            samples=audio.decode(path,16000,audio.probe(path))
            sections,_=audio.segments(samples,16000)
            rows.append((part,label,model.score(sections[0],bundle)))
        print(len(rows),flush=True)
out=root/"ml/evaluation/kaggle"
out.mkdir(exist_ok=True)
with (out/"speech.csv").open("w",newline="") as f:
    writer=csv.writer(f)
    writer.writerow(["excerpt","label","score"])
    writer.writerows(rows)
_,y,s=zip(*rows)
print(confusion_matrix(y,[int(v>=.5) for v in s]),roc_auc_score(y,s))
