# Whole-image detector comparison

See the [large-image pilot](openfake/README.md) for tests on unfamiliar generators, phone camera photos, JPEG recompression and simulated screen views. Its held-out data differs from the earlier 56-image selection below.

## Current still-image selection

General mode and the secondary check in facial mode use the same rules, based on decoded pixels and format.

* For 256 × 256 JPEGs, use [Portrait256](spectrum/README.md) when the existing frontal face locator finds a usable face or an alternate Haar cascade finds a face after histogram equalization. The classifier scores the original RGB image. An explicit portrait override bypasses localization.
* For a short side of at least 224 px and long side above 256 px, use [Organika's SDXL detector](https://huggingface.co/Organika/sdxl-detector) (Swin, artificial class 0, CC BY-NC 3.0). It was trained on SDXL and Wikimedia pairs. Other generators and face swaps may be missed. Missing files trigger a visible SigLIP fallback. Install from backend with `venv/Scripts/python.exe scripts/download_image_models.py`.
* Otherwise use SigLIP. Document and screenshot checks keep using SigLIP.

The facial score stays separate. Opposing low and high signals result in an inconclusive report. No scores are averaged.

Run `backend/venv/Scripts/python.exe ml/evaluation/check_image_routing.py` from the root with local model weights, spectrumTest.npz, the extracted portraits and the research archives. The script compares recorded SigLIP scores with fresh whole-image predictions. These samples informed model selection. They cannot establish expected accuracy on new images.

|Sample and method|Correct at 0.50|Fake flagged|Fake labeled authentic|Real flagged|Inconclusive|
|---|---:|---:|---:|---:|---:|
|200 portraits, SigLIP|90|4|94|14|5|
|[200 portraits, automatic](routing_portraits.csv)|154|34|21|2|64|
|56 mixed images, SigLIP|35|14|13|6|3|
|[56 mixed images, automatic](routing_mixed.csv)|37|13|13|4|5|

Each set is balanced. Only the first numeric column uses a binary cutoff. The remaining columns use the app's 0.25 and 0.90 cutoffs. Portrait256 handled 169 of the 200 portraits. The SDXL detector handled only nine of the 56 mixed inputs. At the app cutoffs, automatic selection flagged one fewer generated image on the mixed set. Generalization to large images and actual face swaps remains uncertain.

## Earlier SigLIP comparison

The [SigLIP checkpoint](https://huggingface.co/Ateeqq/ai-vs-human-image-detector/tree/60e82406916921b823616bee33397baab38af3f0) uses class 0 for AI. The previous ViT used class 1. Both runs used the respective published processor, RGB and softmax. The backend pins the model, processor and file hashes. General image scoring is shared with document and screenshot components.

The comparison used the [eight original portraits](../datasets/image/README.md) and 24 CelebA photos plus 24 synthetic crops from the [local portrait research archives](portrait14/README.md). Selection used seed 719, complete entries in the five available synthetic ranges and SHA-256 deduplication within the archive sample. All 56 original images and their JPEG quality 75 copies went through both models. No training or threshold fitting. This is a model selection check. Identity and training overlap are unknown, the generated grid shares a source and file formats may predict labels. No non-portrait generalization is established.

|Signal at 0.80 or higher|Generated flagged / 28|Photos flagged / 28|
|---|---:|---:|
|Previous, original|0|0|
|Previous, JPEG|0|0|
|SigLIP, original|14|6|
|SigLIP, JPEG|10|5|

SigLIP flagged all four NASA photographs. This table uses the original 0.80 high cutoff. Current general defaults classify scores at or below 0.25 as authentic and scores at or above 0.90 as synthetic. Intermediate scores remain inconclusive. The thresholds describe model output, never verified authorship. Existing reports retain their original model and findings.

Run from the project root with the local evaluation dependencies and archives. The previous checkpoint is listed in general_previous.json.

    backend/venv/Scripts/python.exe ml/evaluation/general_compare.py .local/general_vit_previous AI-generated general_old
    backend/venv/Scripts/python.exe ml/evaluation/general_compare.py backend/model_weights/image/general ai general_siglip

See [previous scores](general_old.csv) and [replacement scores](general_siglip.csv).
