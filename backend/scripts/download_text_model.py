"""Download only the pinned ModernBERT tokenizer, configuration and safe weights."""
import json
from download_image_models import ROOT, install_files

if __name__ == "__main__":
    spec = json.loads((ROOT / "app/detectors/text/manifest.json").read_text())
    install_files("text", spec, ROOT / "model_weights/text_modernbert")
