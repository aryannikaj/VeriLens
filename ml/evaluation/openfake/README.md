# Large whole-image pilot

This experiment tests whether a frozen vision ensemble can reduce false alarms on photos while catching unfamiliar generators. It does not evaluate face swaps, video, identity, or the dedicated screenshot workflow.

## Reproduce in PowerShell

Run from the repository root with the existing backend environment, evaluation dependencies and downloaded general and SDXL checkpoints. Only the first two commands require the network. The download scripts fetch public fixtures and model files. They do not upload images. Model weights and dataset copies live under the ignored .local folder.

```powershell
backend/venv/Scripts/python.exe ml/evaluation/fetch_openfake.py
backend/venv/Scripts/python.exe ml/evaluation/fetch_phones.py
backend/venv/Scripts/python.exe ml/evaluation/extract_openfake.py
backend/venv/Scripts/python.exe ml/evaluation/train_openfake.py
backend/venv/Scripts/python.exe -m pytest -q ml/evaluation/test_openfake.py
```

To check any large still image locally, use `backend/venv/Scripts/python.exe ml/evaluation/score_openfake.py "path-to-photo.jpg"`. The command prints scores and decisions without saving the input, filename, or features. The optional `--legacy` flag repeats the nine large-image cases from the earlier 56-image run. It needs the original local research archives. It writes only the legacy fixtures to legacy.json.

## Sources and split

[Sample manifest](samples.json) lists the IDs, sources, labels and SHA-256 digests. No raw images are included. A changed source or dataset revision requires review. For noncommercial educational research only.

- Livernoche et al., [OpenFake](https://huggingface.co/datasets/ComplexDataLab/OpenFake), CC BY-NC 4.0 for the parent dataset. We used [OpenFakeTiny](https://huggingface.co/datasets/ComplexDataLab/OpenFakeTiny/tree/9a7f5a7b37490f1b7d557c285eef52b09a90d0c2) core, retaining its published splits. Tiny has no separate license tag. Respect upstream source rights. Images are dataset viewer renditions, mostly JPEGs. Original here means that rendition before local transforms.
- Take the first 80, 24 and 48 examples per label from train, validation and test respectively with shorter side at least 256 px, longer side above 256 px and at most 13 MP. The 96 test images include 33 ImageNet and 15 DOCCI negatives and 48 generated positives from nine sources including FLUX.2 Klein, GPT Image 1.5 and Midjourney 7. Some positives originate from video generators. Training negatives are LAION and Pexels. Source, style and encoding may correlate with labels.
- Added 31 real-labeled 1280 px Wikimedia Commons thumbnails from the Taken with device categories. Check the linked file pages in samples.json for creator credits and licenses. Selection required matching camera model metadata, a supported open license and distinct nonempty artist strings. We scanned up to 40 category entries per prefix (initial, D, L and S), stopping at eight per device. The iPhone 13 and Pixel 6 contribute 16 training images. The iPhone 14 and Pixel 7 contribute 15 additional held-out negatives. Metadata and uploader descriptions cannot independently establish authenticity. These thumbnails cannot represent every smartphone, social app or portrait style.
- All 335 sources passed exact file and perceptual duplicate screening. The latter flags Hamming distance at most six between median-thresholded 8 by 8 low-frequency DCT blocks of grayscale thumbnails. This cannot rule out common identities, similar prompts, related frames or overlap with pretraining. There are 176 training, 48 validation and 111 test sources including the separate phone set.

## Method

Score each source in three forms keeping every copy in its source split. The JPEG stress test resizes to 80% with a 960 px maximum edge and saves at quality 75 with 4:2:0 chroma subsampling. The screen test fits the image on a dark 540 by 900 canvas. These approximate ordinary sharing and screenshot changes. They do not reproduce WhatsApp or operating-system screenshot processing. We hold the large-image models fixed even if a resized image would take another route in the app.

The frozen classifiers are [Organika](https://huggingface.co/Organika/sdxl-detector), [SigLIP](https://huggingface.co/Ateeqq/ai-vs-human-image-detector) and [SMOGY](https://huggingface.co/Smogy/SMOGY-Ai-images-detector/tree/fb9aadb85642d707f05b40191689d60f75b9a3e6) (CC BY-NC 4.0). SMOGY is a Swin fine-tune of Organika, so their errors may correlate. Loaders check hashes, model configuration and labels. Feature blocks are mean-pooled last hidden states, synthetic minus real logits, and DCT/residual features from a centered 256 px fit. No source name, EXIF, label or filename enters inference.

Fit class-balanced logistic regressions on 528 training views with training-only standardization, clipping and feature-block scaling. Choose among six feature combinations and four regularization values by mean validation log loss across the three views. Save numeric arrays without pickle. Hold out all test images from fitting and model selection.

[Metrics](metrics.json) include model revisions, validation trials, confusion counts, precision, recall, F1, ROC-AUC, false-positive and false-negative rates. Binary metrics use a 0.50 cutoff on each primary score. For the phone-only set, binary accuracy is specificity. Undefined rates are null. [Predictions](predictions.csv) also give preliminary decisions with 0 for low (at or below 0.25), 1 for high (at or above 0.90) and -1 for inconclusive. The SDXL decision includes the live SigLIP disagreement safeguard. Other columns are standalone candidates. Uncalibrated scores do not prove origin.

Before looking at test scores, we required higher original binary accuracy, no lower transformed accuracy, no additional high-scoring real images on either test set, no additional low-scoring generated images, and no decrease in correct decisions on the balanced set in each view. These are local regression checks. The small, nonrandom sample limits claims about generalization.

## Results and website decision

The selected model uses all feature blocks with C = 10. Training and validation used 176 and 48 distinct sources. On the 96 separate original test images, binary accuracy at 0.50 was 70.83% for SDXL, 79.17% for SMOGY, 80.21% for SigLIP and 79.17% for the ensemble. The ensemble had 31 true positives, 45 true negatives, three false positives and 17 false negatives. Its precision was 91.18%, recall 64.58%, F1 75.61% and ROC-AUC 0.911. It reached 78.13% on the resized JPEGs and 81.25% on simulated screens. It also scored seven of nine previously seen large fixtures correctly versus six for SDXL. The nine fixtures are a regression check only.

At the app cutoffs, the ensemble alone flagged zero real photos in the 96-image set but gave 12 generated images low scores versus four for the standard system. On the additional 15 original phone thumbnails the ensemble gave 12 low scores, three inconclusive and zero high. These comparisons informed the next experiment. We did not replace the default.

### Optional second opinion

Run `backend/venv/Scripts/python.exe ml/evaluation/install_review.py` once with the supplied ensemble.npz before attempting to reproduce training. This verifies the pinned classifier and installs the local SMOGY files from cache or Hugging Face. Re-training may change the artifact hash across environments. The API accepts only the pinned revision.

Choose **Image → Entire image → Advanced options → Add an experimental second opinion**. This sends mode `general_review` to `POST /api/v1/detect/image`. The primary score remains SDXL. The optional ensemble reuses the SDXL and SigLIP passes and adds SMOGY and frequency features. Opposing low and high signals can only change a decision to inconclusive. The report stores the numeric review_score and a finding. No private images enter the public evaluation outputs.

After fixing that rule we checked the next 32 eligible examples per class in the core test split. These 64 additional images passed the same duplicate checks against all prior sources. See [confirmation records](confirmation.json) and [predictions](confirmation.csv). Counts show standard → optional review.

| View | Real flagged / 32 | Generated given low / 32 | Correct / 64 | Inconclusive / 64 |
|---|---:|---:|---:|---:|
| Original | 4 → 1 | 3 → 3 | 32 → 30 | 25 → 30 |
| Resized JPEG | 3 → 1 | 3 → 3 | 35 → 32 | 23 → 28 |
| Simulated screen | 5 → 3 | 4 → 4 | 30 → 26 | 25 → 31 |

The additional check reduced false flags here at the expense of fewer definite answers. These views share sources. No 90% accuracy claim or comparison against external services is supported.

```powershell
backend/venv/Scripts/python.exe ml/evaluation/fetch_confirmation.py
backend/venv/Scripts/python.exe ml/evaluation/extract_openfake.py --splits confirm
backend/venv/Scripts/python.exe ml/evaluation/confirm_review.py
```
