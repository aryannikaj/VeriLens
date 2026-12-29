"""Run the live sampler and two independent signals on the existing held-out clips."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.preprocessing import video
from app.services.video_detection_service import score_frames
from sklearn.metrics import confusion_matrix, roc_auc_score

def main():
    files = json.loads((HERE / "video_sources.json").read_text())["paths"]
    groups = [set(), set()]
    rows = []
    for file in files:
        clip = ROOT / ".local/videoPilot" / Path(file).name
        ids = list(map(int, clip.stem.split("__")[0].split("_")))
        held = ids[0] > 4
        groups[held].update(ids)
        if not held:
            continue
        with TemporaryDirectory() as folder:
            short = Path(folder) / "clip.mp4"
            video.run("ffmpeg", ["-nostdin", *video.source(clip), "-map", "0:v:0",
                                 "-t", "8", "-c:v", "copy", str(short)], 20)
            duration, track = video.probe(short)
            frames, signals, warnings = score_frames(video.extract(short, Path(folder), track))
            if warnings:
                raise RuntimeError(warnings)
        rows.append(dict(clip=clip.name, label=int("/fake/" in file), seconds=duration,
                         frames=[f.model_dump() for f in frames],
                         **{k: v.median_score for k,v in signals.items()}))
        print(len(rows), clip.name, flush=True)
    assert groups[0].isdisjoint(groups[1]) and len(rows) == 18
    metrics = {}
    for key in ("general", "facial"):
        pairs = [(r["label"],r[key]) for r in rows if r[key] is not None]
        y, s = zip(*pairs)
        metrics[key] = dict(scored=len(y), matrix_at_half=confusion_matrix(y,[v >= .5 for v in s]).tolist(),
                            auc=roc_auc_score(y,s) if len(set(y)) == 2 else None)
    print(metrics)
    (HERE / "video_pilot/combined_median.json").write_text(json.dumps(dict(metrics=metrics, clips=rows), indent=2))

if __name__ == "__main__":
    main()
