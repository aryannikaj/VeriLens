# Whole-image detector comparison

The [SigLIP checkpoint](https://huggingface.co/Ateeqq/ai-vs-human-image-detector/tree/60e82406916921b823616bee33397baab38af3f0) uses class 0 for AI. The previous ViT used class 1. Both runs used the respective published processor, RGB and softmax. The backend pins the model, processor and file hashes. General image scoring is shared with document and screenshot components.

The comparison used the [eight original portraits](../datasets/image/README.md) and 24 CelebA photos plus 24 synthetic crops from the [local portrait research archives](portrait14/README.md). Selection used seed 719, complete entries in the five available synthetic ranges and SHA-256 deduplication within the archive sample. All 56 original images and their JPEG quality 75 copies went through both models. No training or threshold fitting. This is a model selection check. Identity and training overlap are unknown, the generated grid shares a source and file formats may predict labels. No non-portrait generalization is established.

|Signal at 0.80 or higher|Generated flagged / 28|Photos flagged / 28|
|---|---:|---:|
|Previous, original|0|0|
|Previous, JPEG|0|0|
|SigLIP, original|14|6|
|SigLIP, JPEG|10|5|

SigLIP flagged all four NASA photographs. Scores at or below 0.20 are labeled low, at or above 0.80 high and otherwise intermediate. Whole-image origin remains inconclusive across all bands. The thresholds describe model output, never verified authorship. Existing reports retain their original model and findings.

Run from the project root with the local evaluation dependencies and archives. The previous checkpoint is listed in general_previous.json.

    backend/venv/Scripts/python.exe ml/evaluation/general_compare.py .local/general_vit_previous AI-generated general_old
    backend/venv/Scripts/python.exe ml/evaluation/general_compare.py backend/model_weights/image/general ai general_siglip

See [previous scores](general_old.csv) and [replacement scores](general_siglip.csv).
