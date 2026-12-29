"""Offline evaluation of lynote-ai/ai-image-detector d3f4976 on existing splits."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / ".local/lyn-weights"
CACHE = ROOT / ".local/openfake"
OUT = Path(__file__).with_name("openfake")
os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_CACHE=str(W / "hub"),
                  TORCH_FORCE_WEIGHTS_ONLY_LOAD="1")
import torch
from PIL import Image, ImageOps
from aidetector import model as lyn
from aidetector.config import SENTRY_CONVNEXT_SMALL_CONFIG, SENTRY_REPO_ID


def checked(name, digest):
    path = W / name
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected file digest for {name}")
    return path


def link(source, target):
    target.parent.mkdir(exist_ok=True, parents=True)
    if not target.exists():
        try:
            target.hardlink_to(source)
        except OSError:
            shutil.copyfile(source, target)
    if not target.samefile(source):
        with source.open("rb") as f, target.open("rb") as g:
            if hashlib.file_digest(f, "sha256").digest() != hashlib.file_digest(g, "sha256").digest():
                raise ValueError(f"Unexpected cache entry {target}")


def load(name):
    if name == "ultra":
        # Use the repository's actual ensemble, with a process-local offline cache.
        for part in ("mini", "hf", "univfd", "sentry"):
            prepare(part)
        os.environ["USERPROFILE"] = os.environ["HOME"] = str(W)
        link(W / "mini.safetensors", W / ".cache/ai-image-detector/nonescape/nonescape-mini-v0.safetensors")
        return lyn.UltraDetector(device="cpu", pretrained=str(W / "open_clip_model.safetensors"),
                                 weight_path=W / "fc_weights.pth", hf_model=str(W))
    return prepare(name)()


def prepare(name):
    if name == "mini":
        path = checked("mini.safetensors", "7a0d0740c813ce199bc32ed16a5f4f4915895c4c9fdee0a98bdbeedd4f3631fd")
        return lambda: lyn.NonescapeMiniDetector(device="cpu", weight_path=path)
    if name == "hf":
        checked("config.json", "387db82fa816d35c202b48359f6e91ee951990d77ed67fbcbe408e5f440071b9")
        checked("preprocessor_config.json", "445c77049d082004aa07593344d5e1f521f1198228bf586196f70ce7ae021414")
        checked("model.safetensors", "4f5d0d4e8e6475faccca9385a2869648bb1f18d3f64c0239ad2bca909d3adc50")
        return lambda: lyn.HuggingFaceImageDetector(str(W), device="cpu")
    if name == "univfd":
        clip = checked("open_clip_model.safetensors", "9ce2e8a8ebfff3793d7d375ad6d3c35cb9aebf3de7ace0fc7308accab7cd207e")
        head = checked("fc_weights.pth", "477100745713bcc957beb2b40859536859b6483fd6301b3b9293151b194c7847")
        return lambda: lyn.AIImageDetector(device="cpu", weight_path=head, pretrained=str(clip))
    if name == "sentry":
        path = checked("epoch_15.pth", "881567eae26008aae030e869c75d4d56b774d7e4e69d5b196496044b10357649")
        # The adapter asks the Hub for a config path even with local weights.
        repo = W / "hub" / ("models--" + SENTRY_REPO_ID.replace("/", "--"))
        revision = "6410dbb09d42187e25af1cca371fac25b1ea8263"
        config = repo / "snapshots" / revision / SENTRY_CONVNEXT_SMALL_CONFIG
        config.parent.mkdir(exist_ok=True, parents=True)
        config.write_bytes((W / config.name).read_bytes())
        (repo / "refs").mkdir(exist_ok=True)
        (repo / "refs/main").write_text(revision)
        # This exact SHA-pinned PyTorch archive contains MMEngine logging objects.
        # End its outer dict after state_dict, before message_hub and optimizer.
        clean = config.parent / path.name
        temp = clean.with_suffix(f".{os.getpid()}.tmp")
        with zipfile.ZipFile(path) as src, zipfile.ZipFile(temp, "x") as dst:
            meta = src.read("archive/data.pkl")
            if meta[52478:52495] != b"bX\x0b\x00\x00\x00message_hub":
                raise ValueError("Unexpected Sentry checkpoint layout")
            dst.writestr("archive/data.pkl", meta[:52479] + b"u.")
            for item in src.namelist():
                if item != "archive/data.pkl":
                    with src.open(item) as inp, dst.open(item, "w") as out:
                        shutil.copyfileobj(inp, out)
        temp.replace(clean)
        return lambda: lyn.SentryConvNeXtDetector(device="cpu", weight_path=clean)
    raise ValueError(name)


def samples():
    confirm = json.loads((CACHE / "confirm.json").read_text())
    phones = [r for r in json.loads((CACHE / "phones.json").read_text())
              if r["split"] == "phone_test"]
    if len(confirm) != 64 or len(phones) != 15:
        raise ValueError("Unexpected evaluation split")
    for row in confirm + phones:
        path = CACHE / row["id"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(row["id"])
    return confirm + phones


def read(path):
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def summarize(rows):
    table = [{"id": r["id"], "label": r["label"]} for r in rows]
    with (OUT / "confirmation.csv").open() as f:
        base = [r for r in csv.DictReader(f) if r["view"] == "original"]
    if [(r["id"], int(r["label"])) for r in base] != [(r["id"], r["label"]) for r in table[:64]]:
        raise ValueError("Earlier benchmark does not match this split")
    for name in ("sdxl", "ensemble", "mini", "hf", "sentry", "univfd", "ultra"):
        if name in ("sdxl", "ensemble"):
            data = base
        else:
            with (W / (name + ".csv")).open() as f:
                data = list(csv.DictReader(f))
            if len(data) != len(table):
                raise ValueError(name)
        for row, item in zip(table, data):
            if row["id"] != item["id"] or row["label"] != int(item["label"]):
                raise ValueError(name)
            row[name] = float(item[name])
        fp = sum(r[name] >= .5 and not r["label"] for r in table[:64])
        fn = sum(r[name] < .5 and r["label"] for r in table[:64])
        phone = sum(r[name] >= .5 for r in table[64:]) if len(data) > 64 else "-"
        print(f"{name:10} {64-fp-fn}/64 correct, {fp} FP, {fn} FN, phone FP {phone}")
    for r in table:
        hybrid = .25 * r["univfd"] + .75 * r["hf"]
        plus = .85 * hybrid + .15 * r["mini"]
        if abs(.2 * plus + .8 * r["sentry"] - r["ultra"]) > 1e-5:
            raise ValueError("Ultra score disagrees with component scores")
    with (OUT / "lynote.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=["mini", "hf", "univfd", "sentry", "ultra", "summary"])
    parser.add_argument("examples", type=Path, nargs="*")
    args = parser.parse_args()
    torch.set_num_threads(4)
    rows = samples()
    if args.name == "summary":
        summarize(rows)
        raise SystemExit
    detector = load(args.name)
    for i, path in enumerate(args.examples):
        print("Example", i + 1, detector.predict_image(read(path)).probability_ai, flush=True)
    values = []
    for i in range(0, len(rows), 4):
        images = [read(CACHE / r["id"]) for r in rows[i:i+4]]
        values.extend(r.probability_ai for r in detector.predict_images(images))
    if len(values) != len(rows) or not all(0 <= v <= 1 for v in values):
        raise ValueError("Invalid prediction batch")
    with (W / (args.name + ".csv")).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "label", args.name])
        writer.writerows((r["id"], r["label"], v) for r, v in zip(rows, values))
    print("Correct", sum((v >= .5) == r["label"] for r, v in zip(rows[:64], values[:64])),
          "/64, phone false positives", sum(v >= .5 for v in values[64:]), "/15")
