# Local ZIP experiments

The user supplied both archives. Local research only. The [Manjil Karki image listing](https://www.kaggle.com/datasets/manjilkarki/deepfake-and-real-images) reports an unknown license and cites [OpenForensics](https://zenodo.org/records/5528418). The [Jordan Bird DEEP-VOICE listing](https://www.kaggle.com/datasets/birdy654/deep-voice-deepfake-voice-recognition) specifies MIT in its description. The listings showed versions 1 and 2 respectively. Exact download versions were not independently verified. Keep archives and derived weights private pending rights review.

The audit read 190,335 JPEGs and found 173,200 distinct file hashes, 5,334 shared across splits and zero conflicting labels. All repeated hashes were excluded, even within a split. Identity, related frames, near duplicates and prior checkpoint overlap remain unknown.

Using seed 1616, select 100/40/60 per class from the provided train/validation/test splits. Apply the existing face locator. Fit balanced logistic regression (C=0.1) to the frozen facial ViT's layer-six mean patch features and final class token on 174 usable training crops. No tuning on validation or test. Compare against the existing facial workflow including portrait routing. At a fixed 0.50 evaluation cutoff on usable images:

|Split|Scored|Previous correct|New correct|Previous AUC|New AUC|
|---|---:|---:|---:|---:|---:|
|Validation|69/80|37|57|0.571|0.851|
|Test|102/120|53|83|0.489|0.883|

On test the new classifier flagged 10 of 51 real images and missed 9 of 51 fake images. At the app's preliminary 0.20/0.80 cutoffs it gave 74 correct, 14 incorrect and 32 inconclusive results including 18 absent usable faces. These are same-dataset results for 256 × 256 face crops only. No evidence of generalization to whole scenes or video.

The audio ZIP passed CRC checks. It contains eight original WAVs and 56 conversions. Score seconds 5–10 from each original and one conversion per source targeting the next speaker alphabetically, wrapping at the end. No training. On 16 correlated excerpts at 0.50 the existing model predicted all real, missing every conversion. AUC was 0.703125. App classification stays inconclusive. Eight speakers and one conversion method are insufficient to select thresholds.

Run in order from the project root with the existing evaluation environment and supplied ZIPs. The scripts save hashes and numerical results. Training writes a candidate to .local and does not replace the installed coefficients.

~~~powershell
backend/venv/Scripts/python.exe ml/evaluation/audit_archives.py
backend/venv/Scripts/python.exe ml/evaluation/kaggle_faces.py
backend/venv/Scripts/python.exe ml/evaluation/deep_voice.py
~~~

[Validation](Validation.csv) · [Test](Test.csv) · [Metrics](faces.json) · [Speech](speech.csv). Label 1 means fake. Blank scores indicate no usable face.
