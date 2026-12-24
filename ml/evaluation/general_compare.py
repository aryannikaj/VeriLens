"""Compare fixed checkpoints on local portraits. See GENERAL.md for source limitations."""
import csv
import hashlib
import io
import json
import random
import sys
import zipfile
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification
from portrait14 import Sections, blocks, data, root
from image.evaluate import samples, HERE

torch.set_num_threads(4)


def inputs():
    config = json.loads((HERE / "evaluation_config.json").read_text())
    for item, _, image in samples(config):
        yield item["id"], item["label"], image
    rng = random.Random(719)
    seen = set()
    for label, source in enumerate([data / "real_faces_celeba.zip", Sections()]):
        with zipfile.ZipFile(source) as z:
            files = [i for i in z.infolist() if i.filename.lower().endswith((".png",".jpg",".jpeg"))
                     and i.file_size < 2_000_000 and (not label or any(
                         s <= i.header_offset and i.header_offset+i.compress_size+512 < s+5000000
                         for s in blocks))]
            rng.shuffle(files)
            count = 0
            for item in files:
                raw = z.read(item)
                digest = hashlib.sha256(raw).hexdigest()
                if digest in seen:
                    continue
                seen.add(digest)
                with Image.open(io.BytesIO(raw)) as im:
                    yield digest, label, im.convert("RGB")
                count += 1
                if count == 24:
                    break
            assert count == 24


@torch.inference_mode()
def compare(path, label, name):
    processor = AutoImageProcessor.from_pretrained(path, local_files_only=True, use_fast=False)
    model = AutoModelForImageClassification.from_pretrained(path, local_files_only=True,
                                                            use_safetensors=True).eval()
    idx = model.config.label2id[label]
    with Path(__file__).with_name(name+".csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id","label","original","jpeg75"])
        for key, y, image in inputs():
            buf = io.BytesIO()
            image.save(buf, "JPEG", quality=75)
            with Image.open(buf) as jpeg:
                x = processor(images=[image,jpeg], return_tensors="pt")
                scores = model(**x).logits.softmax(-1)[:,idx].tolist()
            writer.writerow([key,y,*scores])
            f.flush()


if __name__ == "__main__":
    compare(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
