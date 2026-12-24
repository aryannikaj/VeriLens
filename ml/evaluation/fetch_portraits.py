"""Download the fixed noncommercial research subset for portrait14.py."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "backend/scripts"))
from download_image_models import digest, fetch, weights

base = ("https://huggingface.co/datasets/Eren8705/real-vs-ai-cropped-faces/"
        "resolve/4d5ce02195f5b750af2b668facac899be382ed0c/")
sections = {
    894526532: "f7eb63310d61260d99bb82c4893ae5aafe9ade817285851390774032428cda99",
    954111678: "a7e447b36651aaedfc3fb7de90877cdad4a66932fece9630efcd4bda18c2492e",
    541844765: "49137bd5391a642322d791288ae58e8f8c4acaa35a82c0f78ec115012dc0f230",
    995655505: "1858bbbb59dc64e696c5787eb0fd50f865928ab7fdae0b8643da7c1d6092f441",
    1070387828: "b0109dc17febd2e53945a3986173c25a4c1bc4594bd23b8a90a36e2d630ea547",
    10000000: "fc4eeeaf37f4ee79266619ea45290edc4823071139166ce5ee83d40301498697",
    357930217: "94748caf8410ab8492020963b8dcd8566d9ed9a6886d25eaa41b7372bc743b78",
    848809622: "5cc3031850cfb80d9f06182836c7e615b700108a6c236ad804d82c43ea495b39",
    932016801: "16f147433b1236314e9d8ab5420f563cae7c135d84ab72ecce7e863c5989ff23",
    1114536233: "a16eb9488c9d074c7aa4592f45c8bb9499c481322e6bcd61032b4d9a32076a4c",
    1149900000: "c3b085dc7eee7d363ec4272f88035b22cc8eee09b7bef954c061bbb79854821b",
}
folder = root / ".local"
folder.mkdir(exist_ok=True)
real = folder / "real_faces_celeba.zip"
if not real.exists():
    weights(base + real.name, real, 104919738)
if digest(real) != "703be62a97ee6eac9037448f46d1742f9957e3262c02ced54b6e15191954faf6":
    raise ValueError(real)
for start, expected in sections.items():
    path = folder / ("tail14" if start == 1149900000 else f"block{start}")
    if not path.exists():
        fetch(base+"fake_faces.zip", path, "--range", f"{start}-{min(start+4999999,1154264804)}")
    if digest(path) != expected:
        raise ValueError(path)
