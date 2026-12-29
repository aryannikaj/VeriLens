"""Cache a pinned, class-balanced OpenFakeTiny pilot. Network access is opt-in."""

import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import sleep

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".local/openfake"
MANIFEST = Path(__file__).with_name("openfake") / "samples.json"
REV = "9a7f5a7b37490f1b7d557c285eef52b09a90d0c2"
DATASET = "ComplexDataLab/OpenFakeTiny"
SPLITS = {"train": 80, "validation": 24, "test": 48}
SMOGY = "Smogy/SMOGY-Ai-images-detector"
SMOGY_REV = "fb9aadb85642d707f05b40191689d60f75b9a3e6"
WEIGHTS = ROOT / ".local/candidates/Smogy"
HASHES = {
    "model.safetensors": "7076a3794f258075c499156c3f44d0d2528426694e74993549270d5d362b413b",
    "config.json": "d4bafde52656a7cf8798d7c31af22347765c2739b25dec5faf5c62d2ec8986a3",
    "preprocessor_config.json": "5f37dd312775083c2ca1bd85b5935989cb128eb7f803aae5ba88381e4a4786b5",
}


def request(url, **kwargs):
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=65, **kwargs)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 3:
                raise
            sleep(2**attempt)


def select(split, count):
    left = {"real": count, "fake": count}
    for offset in range(0, 600, 100):
        r = request(
            "https://datasets-server.huggingface.co/rows",
            params=dict(dataset=DATASET, config="core", split=split, offset=offset, length=100),
        )
        if r.headers.get("X-Revision") != REV:
            raise ValueError("Dataset revision changed")
        for item in r.json()["rows"]:
            row = item["row"]
            image = row["image"]
            label = row["label"]
            w, h = image["width"], image["height"]
            if not left[label] or min(w, h) < 256 or max(w, h) <= 256 or w * h > 13_000_000:
                continue
            left[label] -= 1
            yield (
                dict(
                    id=f"{split}-{item['row_idx']}",
                    split=split,
                    label=int(label == "fake"),
                    source=row["model"],
                    width=w,
                    height=h,
                ),
                image["src"],
            )
            if not sum(left.values()):
                return
    raise ValueError(f"Insufficient samples {left}")


def fetch(item):
    row, url = item
    target = CACHE / row["id"]
    if not url.startswith(
        f"https://datasets-server.huggingface.co/cached-assets/{DATASET}/--/{REV}/"
    ):
        raise ValueError("Unexpected image source")
    if not target.exists():
        with request(url, stream=True) as r:
            data = r.raw.read(10 * 1024**2 + 1, decode_content=True)
        if len(data) > 10 * 1024**2:
            raise ValueError("Too large")
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.size != (row["width"], row["height"]):
                raise ValueError("Incorrect dimensions")
            im.verify()
        target.write_bytes(data)
    row["sha256"] = sha256(target.read_bytes()).hexdigest()
    return row


def download():
    CACHE.mkdir(exist_ok=True, parents=True)
    reference = json.loads(MANIFEST.read_text(encoding="utf8"))
    with ThreadPoolExecutor(6) as pool:
        for split, count in SPLITS.items():
            rows = []
            for r in pool.map(fetch, select(split, count)):
                rows.append(r)
                if len(rows) % 20 == 0:
                    print(split, len(rows), flush=True)
            if rows != [
                r for r in reference if r["split"] == split and not r["id"].startswith("commons-")
            ]:
                raise ValueError(f"Cached images differ from the pilot for {split}")
            (CACHE / f"{split}.json").write_text(json.dumps(rows, indent=2))
    WEIGHTS.mkdir(exist_ok=True, parents=True)
    for name, digest in HASHES.items():
        path = WEIGHTS / name
        if not path.exists():
            with request(
                f"https://huggingface.co/{SMOGY}/resolve/{SMOGY_REV}/{name}", stream=True
            ) as r:
                tmp = path.with_suffix(".part")
                with tmp.open("wb") as f:
                    for block in r.iter_content(1024**2):
                        f.write(block)
                if sha256(tmp.read_bytes()).hexdigest() != digest:
                    raise ValueError("Invalid model download")
                tmp.replace(path)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checkpoint mismatch {name}")
    print("Verified OpenFakeTiny and SMOGY")


if __name__ == "__main__":
    download()
