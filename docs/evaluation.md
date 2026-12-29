# Local reliability checks

> Historical notes. For current setup, supported features and commands, use the [project README](../README.md).

## Evaluation design

[Portrait pilot v1 sources and usage](../ml/datasets/image/README.md) · [Fixed manifest](../ml/evaluation/image/evaluation_config.json)

The evaluation uses all four April 2026 NASA HQ portrait search matches credited to NASA/Bill Ingalls (label 0) and all four panels of one original OpenAI imagegen sheet (label 1, generator version unknown). These educational fixtures were fixed in Phase 4. All eight are test-only. No local training, validation, fitting or threshold changes took place. This is a repeatability check on previously seen examples. The four generated panels share a source and all photographs share a photographer. The source files postdate the checkpoints, but training identity overlap cannot be ruled out. No face swaps are represented. Independent generalization evaluation remains pending for both image models.

[General predictions](../ml/evaluation/phase12/general/predictions.csv) · [General metrics](../ml/evaluation/phase12/general/metrics.json) · [Facial predictions](../ml/evaluation/phase12/facial/predictions.csv) · [Facial metrics](../ml/evaluation/phase12/facial/metrics.json)

The JSON files record model revisions and paired changes. Each folder includes plots and a per-variant report. Binary evaluation uses a fixed 0.50 cutoff on scored samples. Matrices use actual rows and predicted columns in label order 0, 1. Coverage measures how often the application's separate preliminary 0.20/0.80 rules returned a class. It includes all samples in the denominator.

|Mode|Matrix|Accuracy|Precision / recall / F1|AUC|FPR / FNR|Coverage / inconclusive|
|---|---|---|---|---|---|---|
|General|[[4,0],[4,0]]|50%|0 / 0 / 0|0.6875|0% / 100%|100% / 0%|
|Facial|[[3,1],[4,0]]|37.5%|0 / 0 / 0|0.1875|25% / 100%|87.5% / 12.5%|

General precision is undefined with no predicted positives and exported as zero by convention. Both models missed every generated panel at 0.50. Low scores cannot establish authenticity.

### Paired robustness

All transformations use in-memory copies of the same eight samples. General binary accuracy stayed at 50% and no general application labels changed. Facial binary accuracy changes below use only samples scored in both conditions. Label changes include abstentions.

|Transformation|Common scores|Facial change in percentage points|Application labels changed out of 8|
|---|---:|---:|---:|
|JPEG quality 65|8|+25|4|
|Long edge 512|8|+12.5|0|
|Long edge 256|8|+25|2|
|Gaussian blur radius 1|8|+12.5|2|
|Central 90% crop|7|0|3|

Cropping lost one face. The remaining two correct results out of seven cannot be compared directly with three out of eight. A change on this small set gives no reliable basis for recommending a transformation.

## Pending independent evaluations

- Video has one re-encoded portrait fixture and no labeled genuine/manipulated video cohort. Keep a source video, all frames and derivatives together and separate identities across future splits where possible.
- Speech has a single human LibriSpeech clip and no comparable synthetic cohort. Separate speakers, sources and generators.
- Text has a familiar published human passage and one generated fixture with a repeated variant. Training overlap, repetition and source differences prevent independent evaluation. Keep source passages and rewrites grouped.
- Documents and screenshots use constructed fixtures for extraction, OCR and component checks. Neither has an independent labeled benchmark or a combined authenticity classifier. Evaluate OCR against transcripts and each component against its own labels separately when available.

No accuracy or coverage estimate is inferred from smoke checks. Existing application policies keep these five workflows inconclusive. No new detector or threshold was introduced.

## Reproduction

Run from the project root in PowerShell with the existing virtual environment, local model snapshots, FFmpeg, English Tesseract, Chrome and isolated PostgreSQL test database. The local smoke paths refer to the authorized Phase 5–9 fixtures. Ordinary tests use no external network. The browser suite includes labeled, isolated transport-double tests for client error handling. Real inference checks use local API responses.

```powershell
$env:HF_HUB_OFFLINE='1'; backend/venv/Scripts/python.exe ml/evaluation/image/evaluate.py --output ml/evaluation/phase12
backend/venv/Scripts/python.exe ml/evaluation/phase12/check_results.py
Set-Location frontend
npm.cmd run build
Set-Location ..
$env:AUDIO_SMOKE=(Resolve-Path .local/speech-smoke.flac).Path
$env:VIDEO_SMOKE=(Resolve-Path .local/video-smoke.mp4).Path
$env:TEXT_SMOKE='1'
$env:DOCUMENT_SMOKE=(Resolve-Path .local/doc-smoke.pdf).Path
$env:SCREENSHOT_SMOKE=(Resolve-Path .local/screenshot-smoke.png).Path
$env:HF_HUB_OFFLINE='1'
$env:IMAGE_SMOKE='1'
Set-Location backend
venv/Scripts/python.exe -m pytest -q -k "not test_real_"
venv/Scripts/python.exe -m pytest -q -k test_real_
Set-Location ../frontend
npm.cmd run smoke
```

## Run results

- Ordinary backend checks passed 132/132. The separate real-model run passed 6/6. Each command deselects the other group. No skips. Both runs reported the same Starlette TestClient HTTPX deprecation warning.
- The image smoke checks both modes, a real no-face abstention, saved score and revision, cross-user denial and upload cleanup. The other smoke checks reuse the existing authorized local fixtures.
- Frontend production build including TypeScript passed.
- Chrome smoke passed all six local workflows, saved report and PDF checks, partial coverage, post-scan account isolation and client error handling.
- Both CPU evaluation runs completed. The local Matplotlib font cache was unwritable, but both plots per mode were produced. The offline checker verified 96 prediction rows across the two modes, including hashes, label consistency, confusion matrices, AUC, coverage and classification changes.
