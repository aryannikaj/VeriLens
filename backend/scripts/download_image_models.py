"""Fetch only pinned public artifacts. Verify before replacing any installed file."""
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MODELS = json.loads((ROOT / "app/detectors/image/manifest.json").read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url, dest, *options):
    subprocess.run(["curl", "-4", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                    "--retry", "4", "--connect-timeout", "20", "--max-time", "180",
                    *options, url, "-o", str(dest)], check=True)


def weights(url, dest, size):
    step = 8 * 1024**2
    def part(start):
        path = dest.with_suffix(f".{start}.part")
        stop = min(size, start + step)
        fetch(url, path, "--range", f"{start}-{stop-1}")
        if path.stat().st_size != stop-start:
            raise ValueError("Unexpected download length")
        return path

    with ThreadPoolExecutor(4) as pool, dest.open("wb") as out:
        for path in pool.map(part, range(0, size, step)):
            with path.open("rb") as source:
                copyfileobj(source, out)
            path.unlink()


def install(mode):
    install_files(mode, MODELS[mode], ROOT / "model_weights/image" / mode)


def install_files(mode, spec, directory):
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as tmp:
        for name, expected in spec["sha256"].items():
            target, new = directory/name, Path(tmp)/name
            if target.exists() and digest(target) == expected:
                continue
            url = f"https://huggingface.co/{spec['id']}/resolve/{spec['revision']}/{name}"
            if name == "model.safetensors":
                weights(url, new, spec["size"])
            else:
                fetch(url, new)
            if digest(new) != expected:
                raise ValueError(f"Hash mismatch: {mode}/{name}")
            new.replace(target)
            print(mode, name, target.stat().st_size, expected, flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as workers:
        list(workers.map(install, MODELS))
