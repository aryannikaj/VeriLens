# Video pilot

The [angads24/deepfake-video collection](https://huggingface.co/datasets/angads24/deepfake-video/tree/3470af66b50e6d715f108bdfa67342907137e1f4) lists CC BY-SA 4.0. See video_sources.json for the exact paths. The real and fake folders supply the labels. We selected talking, podium, meeting, kitchen_still and conversation scenes with a matching first ID and scene in both folders, keeping one fake per real filename. This matching does not prove identical footage.

The first 8 seconds requested with FFmpeg stream copy (packet boundaries may vary) go through the normal duration check, ten-bin sampler and largest-face locator. Both scores use identical crops and the frozen shunda012/vit-deepfake-detector at 2e4603843cfc4f3458cfe3f672cdb22869c89a3e. The candidate uses logistic regression on mean layer-six patch features and the last CLS vector. Each usable training clip has total weight ten. Both methods average frame scores per clip. A missing face produces no score.

Training uses first IDs 01–04 with second IDs 01–04 or 20 and above. Held-out clips use IDs 05–19 in both positions where present. Both ID sets are checked for disjointness before fitting. No validation split or threshold tuning. The 0.5 cutoff is an experiment only. Rows in each matrix are real and fake, columns are predicted real and fake. Identity beyond filenames and overlap with backbone training are unknown. Repeated scenes, few actors and a single collection limit generalization.

From the repository root, put the listed MP4s by basename in .local/videoPilot. Use a fresh cache when changing inputs, weights or preprocessing. Cached feature arrays stay local.

    backend/venv/Scripts/python.exe ml/evaluation/video_features.py
    backend/venv/Scripts/python.exe ml/evaluation/video_probe.py

## Results

32 training clips contributed 279 usable frames. All 18 test clips returned scores. At 0.5, the original mean correctly classified 12/18 (66.7%, ROC-AUC 0.741), with five false alarms and one missed manipulation. Video1 correctly classified 13/18 (72.2%, ROC-AUC 0.864), with three false alarms and two missed manipulations. See video_pilot/results.json. One extra correct prediction does not establish a reliable improvement. The application keeps both scores separate and all verdicts inconclusive.
