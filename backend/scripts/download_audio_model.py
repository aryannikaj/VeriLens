"""Install the pinned speech model without downloading executable code."""
import json
from download_image_models import ROOT, install_files

if __name__ == "__main__":
    spec = json.loads((ROOT / "app/detectors/audio/manifest.json").read_text())
    install_files("audio", spec, ROOT / "model_weights/audio")
