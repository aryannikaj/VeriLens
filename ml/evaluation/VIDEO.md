# Video pilot

The [angads24/deepfake-video collection](https://huggingface.co/datasets/angads24/deepfake-video/tree/3470af66b50e6d715f108bdfa67342907137e1f4) lists CC BY-SA 4.0. See video_sources.json for the exact paths. The real and fake folders supply the labels. We selected talking, podium, meeting, kitchen_still and conversation scenes with a matching first ID and scene in both folders, keeping one fake per real filename. This matching does not prove identical footage.

The first 8 seconds requested with FFmpeg stream copy (packet boundaries may vary) go through the normal duration check, ten-bin sampler and largest-face locator. Both scores use identical crops and the frozen shunda012/vit-deepfake-detector at 2e4603843cfc4f3458cfe3f672cdb22869c89a3e. The candidate uses logistic regression on mean layer-six patch features and the last CLS vector. Each usable training clip has total weight ten. Both methods average frame scores per clip. A missing face produces no score.

Training uses first IDs 01–04 with second IDs 01–04 or 20 and above. Held-out clips use IDs 05–19 in both positions where present. Both ID sets are checked for disjointness before fitting. No validation split or threshold tuning. The 0.5 cutoff is an experiment only. Rows in each matrix are real and fake, columns are predicted real and fake. Identity beyond filenames and overlap with backbone training are unknown. Repeated scenes, few actors and a single collection limit generalization.

From the repository root, put the listed MP4s by basename in .local/videoPilot. Use a fresh cache when changing inputs, weights or preprocessing. Cached feature arrays stay local.

    backend/venv/Scripts/python.exe ml/evaluation/video_features.py
    backend/venv/Scripts/python.exe ml/evaluation/video_probe.py

## Results

32 training clips contributed 279 usable frames. All 18 test clips returned scores. At 0.5, the original mean correctly classified 12/18 (66.7%, ROC-AUC 0.741), with five false alarms and one missed manipulation. Video1 correctly classified 13/18 (72.2%, ROC-AUC 0.864), with three false alarms and two missed manipulations. See video_pilot/results.json. One extra correct prediction does not establish a reliable improvement. These historical results used Haar crops. The application keeps all verdicts inconclusive.

## Combined video reports

POST /api/v1/detect/video accepts the multipart file field. The default mode=combined samples up to VIDEO_MAX_FRAMES (10 maximum) at the first available presentation timestamp in each equal time bin. mode=general disables faces. Explicit mode=facial runs only the facial detector. The original score fields use the facial median in that mode and the full-frame median otherwise. Disabled signals are null. A failed sample is excluded from its signal only and later frames still run. Each signal uses the median of its scored frames, averaging the two middle values for even counts. No usable scores yields null. Historical mean reports retain their original labels. The earlier mean-based benchmark below is preserved. Missing models never substitute for one another. No audio or motion analysis is performed.

[SigLIP model card](https://huggingface.co/Ateeqq/ai-vs-human-image-detector/tree/60e82406916921b823616bee33397baab38af3f0) describes 60,000 generated and 60,000 human still images and reports overfitting concerns. The pinned local processor resizes and normalizes each RGB frame. The facial model receives only the largest suitable YuNet crop. Both models use their configured positive class. Scores cannot prove video origin.

### Held-out rerun with YuNet

Run backend/venv/Scripts/python.exe ml/evaluation/video_combined.py from the root with the local files above. [Per-frame and clip results](video_pilot/combined.json) use the same public, ungated CC BY-SA 4.0 source revision and eight-second excerpt method as the original pilot. All frames of a source stay together. The 18 clips (nine real and nine manipulated) were excluded from Video1 training, but were used in earlier tests. No fitting or threshold selection here.

| Signal | Frames scored | Clips scored | TN / FP / FN / TP at 0.50 | Accuracy | ROC-AUC |
|---|---:|---:|---|---:|---:|
| Full frame | 180/180 | 18/18 | 1 / 8 / 1 / 8 | 50.0% | 0.519 |
| Facial ViT | 179/180 | 18/18 | 4 / 5 / 1 / 8 | 66.7% | 0.716 |

The 0.50 comparison is diagnostic only. App verdicts remain 100% inconclusive. This small face-manipulation collection cannot validate fully generated scenes. Evaluation on independently sourced, licensed text-to-video and image-to-video clips with matched real footage and compression remains pending. No decision thresholds have been validated.

## Video1-YuNet

The training scripts now call the same locate_video routine as the API. New caches use .yunet.npy to avoid mixing old Haar crops into training. The new face-swap coefficients use 318 frames from 32 training clips, with the original split and fitting settings. The API loads backend/app/detectors/image/video_yunet.npz after checking its SHA-256 digest. Keep the training output separate until evaluated and verified.

On the same 18 held-out clips with YuNet crops, the old Haar-trained head had 3 false positives and 2 misses (ROC-AUC 0.827). The [retrained head](video_pilot_yunet/results.json) had 2 false positives and 3 misses (ROC-AUC 0.852). Both got 13/18 at the diagnostic 0.50 cutoff. These repeated comparisons do not establish a general accuracy improvement. The earlier combined.json contains the old head's scores.

VIDEO_MAX_CONCURRENT_INFERENCES defaults to one independently of the image slot. A video and an image can now run concurrently, so allow memory for both. Configured video thresholds are recorded for research only. The verdict stays inconclusive.
