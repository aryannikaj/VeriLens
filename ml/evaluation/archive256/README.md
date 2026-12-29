# Archive256 experiment

The user-supplied archive contains 200,000 256×256 JPEGs. Dataset version and redistribution rights are unverified. The files remain local. CSV 1 maps to real and 0 maps to ai_images. Training uses synthetic as positive. We pooled the provided splits because frames and augmentations could cross boundaries. We removed 4,909 augmentation entries and dropped three further entries during decoding and exact pixel deduplication.

The first eight hex digits of SHA256 of archive73: plus a filename-based group key modulo 10 assign 0 to test, 1 to validation and the rest to training. Keys group recognizable video frames and some manipulation pairs. There are 133,304 distinct groups. Identities, related videos, near duplicates and overlap with earlier datasets cannot be ruled out.

Run from the project root in PowerShell with the existing backend environment.

```powershell
backend/venv/Scripts/python.exe ml/evaluation/prepare_archive.py
backend/venv/Scripts/python.exe ml/evaluation/train_archive.py
backend/venv/Scripts/python.exe ml/evaluation/compare_archive.py
```

Three small neural networks use existing DCT and residual features, training-only normalization and validation loss for checkpoint selection. The mean logit passes through a sigmoid. This is an uncalibrated model score. The candidate uses zero CNN weight. Training used 156,525 examples and validation used 18,558.

At 0.50 the candidate scored 74.50% accuracy on 20,005 held-out images. With the app cutoffs of 0.25 and 0.90, 11,969 were inconclusive, 206 real images scored high and 407 synthetic images scored low. See metrics.json and predictions.csv.

On the same balanced 2,000 test images sampled with seed 137, the previous portrait model scored 50.75% and Archive256 scored 73.30%. Re-encoding at JPEG quality 75 gave 50.50% and 73.40% respectively. See comparison.json and comparison.csv. This compares direct model calls outside automatic routing.

On the earlier 10,785-image test set the candidate scored 48.90% using cached spectrumTest.npz features (legacy.json), compared with 86.12% recorded in ../spectrum/metrics.json. Keep this checkpoint experimental. Neither benchmark establishes performance on full-size phone photos.
