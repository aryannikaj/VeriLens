"""Install the verified experimental second opinion separately from the standard models."""

import shutil
import sys
from fetch_openfake import ROOT, WEIGHTS, request, SMOGY, SMOGY_REV

sys.path.insert(0, str(ROOT / "backend"))
from app.detectors.image.review import DIRECTORY, HASHES, REVISION, verify

if __name__ == "__main__":
    DIRECTORY.mkdir(exist_ok=True, parents=True)
    for name, digest in {**HASHES, "ensemble.npz": REVISION}.items():
        target = DIRECTORY / name
        if target.is_file():
            verify(target, digest)
            continue
        source = (ROOT / "ml/evaluation/openfake" if name == "ensemble.npz" else WEIGHTS) / name
        tmp = target.with_suffix(".part")
        if source.is_file():
            shutil.copyfile(source, tmp)
        elif name != "ensemble.npz":
            with request(
                f"https://huggingface.co/{SMOGY}/resolve/{SMOGY_REV}/{name}", stream=True
            ) as r:
                with tmp.open("wb") as stream:
                    for chunk in r.iter_content(1024**2):
                        stream.write(chunk)
        else:
            raise FileNotFoundError(source)
        verify(tmp, digest)
        tmp.replace(target)
    print("Verified optional review files")
