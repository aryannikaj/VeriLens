# Portrait256 experiment

Use Image Detection → AI-Generated Image Detection. Automatic selection uses Portrait256 for detected faces in 256 × 256 JPEGs. If the locator misses a portrait, select the Portrait256 checkbox (API mode `portrait_256`). Select an original cropped portrait. Resizing a screenshot or a full-size portrait to fit the input changes the evidence.

## Scope

Local sample of Manjil Karki's Deepfake and real images dataset, extracted under `ml/datasets/Deepfake and real images/Dataset`. No version identifier was supplied. Train contained 17,712 real and 70,001 fake files in this snapshot. Test contained 5,413 real and 5,492 fake files. The validation directory was absent.

We intersected the extracted paths with the prior archive audit's unique file hashes, verified bytes before decoding and kept one copy per decoded RGB hash, giving Test priority. We excluded the 120 previously examined Test portraits. We sampled equal numbers per class in Train without replacement (seed 197), then stratified the 21,244 images into 18,057 training and 3,187 validation examples (seed 42). The independent folder split is by file. Identity, source video and near-duplicate overlap are unknown. Dataset-specific compression, face alignment, acquisition or generation methods may explain some performance.

Three shallow neural classifiers learned from frequency and texture features. A separate four-stage convolutional network learned from 64 × 64 RGB thumbnails, using horizontal flips, AdamW and 12 epochs on CPU. We selected its checkpoint by validation accuracy and selected a mixture in quarter steps by validation accuracy before evaluating Test. No model uses filenames as inputs. The test JPEG quality 75 transformation uses a copy in memory.

## Reproduction on this machine

Requires backend/requirements-evaluation.txt, the original extracted directory snapshot and .local/unique_images.csv from the existing archive audit. The previous archive is unnecessary when that index is present. Retain the index. Do not train against the held-out test labels.

From the repository root in PowerShell run in order, waiting for each command to finish.

```powershell
backend/venv/Scripts/python.exe ml/evaluation/prepare_spectrum.py
backend/venv/Scripts/python.exe ml/evaluation/train_spectrum.py
backend/venv/Scripts/python.exe ml/evaluation/baseline_spectrum.py
backend/venv/Scripts/python.exe ml/evaluation/train_portrait_cnn.py
backend/venv/Scripts/python.exe ml/evaluation/eval_spectrum.py
backend/venv/Scripts/python.exe ml/evaluation/export_portrait.py
```

The export writes .local/portrait256.safetensors. For a new release verify the metrics first, copy the file to backend/app/detectors/image/ and pin its printed SHA-256 in portrait_spectrum.py. Restart the API. The large source datasets, derived tensors and intermediate checkpoints stay local.

## Held-out results

The selected model combines 75% CNN output with 25% frequency ensemble output. Validation accuracy was 92.50%. At the fixed 0.50 benchmark cutoff, test accuracy was 86.12% on 10,785 original JPEGs. Rows in the matrix are actual Real and Fake, columns are predicted Real and Fake.

|Actual|Predicted real|Predicted fake|
|---|---:|---:|
|Real|4,651|702|
|Fake|795|4,637|

Precision was 86.85%, recall 85.36%, F1 86.10%, ROC-AUC 0.9288 and false positive rate 13.11%. On the same 200 test examples (100 per class) the general SigLIP scored 45.0% and Portrait256 scored 82.5%. JPEG quality 75 copies scored 82.5% with Portrait256. Both classifiers flagged 15 of the 100 real examples at the binary cutoff. The accuracy gain on this subset came from detecting more fakes.

The website uses the general cutoffs of 0.25 and 0.90. With these cutoffs, 6,422 received a label (432 errors) and 4,363 were inconclusive. Do not interpret a model score as proof or a guarantee on arbitrary portraits.

See metrics.json, training.json, blend.json, split.csv, baseline.csv and predictions.csv for the recorded outputs.
