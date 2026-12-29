"""Compare the saved candidate and previous portrait model on the same test images."""
from prepare_archive import base, group, cache, hashlib, np, Image, csv
from train_archive import metrics, out, torch, load_file, json
from app.detectors.image import portrait_spectrum as portrait
from io import BytesIO


def compare():
    torch.set_num_threads(4)
    with (cache/"index.csv").open() as f:
        test = [r for r in csv.DictReader(f) if r["split"]=="test"]
    rng = np.random.default_rng(137)
    selected = []
    for label in ("0","1"):
        subset = [r for r in test if r["synthetic"]==label]
        selected.extend(rng.choice(subset,1000,replace=False))
    lookup = {r["sha256"]:r for r in selected}
    groups = {r["group"] for r in selected}
    old = portrait.load()
    state = load_file(str(out/"archive256.safetensors"))
    new = (state["weight"].item(), None, {k[5:]:v.numpy() for k,v in state.items() if k.startswith("freq.")})
    with (out/"predictions.csv").open() as f:
        expected = {r["sha256"]:float(r["score"]) for r in csv.DictReader(f)}
    results = []
    for folder in ("real","ai_images"):
        for path in sorted((base/folder).glob("*.jpg")):
            g = hashlib.sha256(("archive73:"+group(path.name)).encode()).hexdigest()
            if g not in groups:
                continue
            with Image.open(path) as im:
                rgb = im.convert("RGB")
            key = hashlib.sha256(rgb.tobytes()).hexdigest()
            if key not in lookup:
                continue
            label = int(lookup.pop(key)["synthetic"])
            buf = BytesIO()
            rgb.save(buf,"JPEG",quality=75)
            with Image.open(buf) as jpeg:
                copies = [rgb, jpeg.convert("RGB")]
            scores = [portrait.predict(image,bundle)["synthetic_score"]
                      for image in copies for bundle in (old,new)]
            assert abs(scores[1]-expected[key]) < .0001
            results.append([key,label,*scores])
    assert len(results)==2000
    cols = ["previous","candidate","previous_jpeg75","candidate_jpeg75"]
    with (out/"comparison.csv").open("w",newline="") as f:
        w = csv.writer(f)
        w.writerow(["sha256","synthetic",*cols])
        w.writerows(results)
    y,*scores = np.array([r[1:] for r in results]).T
    summary = {name:metrics(y,score) for name,score in zip(cols,scores)}
    summary["previous_revision"] = portrait.REVISION
    (out/"comparison.json").write_text(json.dumps(summary,indent=2))
    print(summary)


if __name__ == "__main__":
    compare()
