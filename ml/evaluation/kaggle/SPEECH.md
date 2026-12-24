# DEEP-VOICE speaker-pair evaluation

Run `backend/venv/Scripts/python.exe ml/evaluation/speech_probe.py` from the project root with the local evaluation packages, speech checkpoint, FFmpeg and user-supplied `ml/datasets/DEEP-VOICE.zip`. The [dataset notes](README.md) identify the source. The script writes numeric scores, aggregate metrics and a local candidate file. It does not replace the installed classifier.

## Protocol

- Use all eight original recordings and eight of 56 RVC conversions. Sort the speaker names and pair adjacent entries. Use both conversion directions within each pair. Read four nonoverlapping four-second windows per file starting at seconds 12, 26, 42 and 60. Decode to mono 16 kHz through the application pipeline. The earlier five-second pilot used different windows and conversion pairings.
- Hold out each pair once, including every appearance of either person as source or conversion target. Each training fold has 48 excerpts and each held-out fold has 16. No threshold search. The pretrained checkpoint's original training overlap is unknown.
- Keep Wav2Vec2 frozen. Concatenate temporal means and standard deviations of hidden states 3 and 9. Fit logistic regression with C=0.1 on clean training windows only. Compare with the original classification head on identical inputs. Repeat scoring with additive Gaussian noise at approximately 20 dB signal-to-noise ratio, seed 1617.
- [Predictions](speech_probe.csv) are out-of-fold. [Metrics](speech_probe.json) use 0 for real, 1 for converted, actual rows and predicted columns. Binary comparison uses 0.50. The final candidate is refit on all 64 clean windows. It has no independent test result.

## Interpretation

|Input and classifier|Correct / 64|Real flagged / 32|Converted missed / 32|ROC-AUC|
|---|---:|---:|---:|---:|
|Clean original|33|0|31|0.751|
|Clean probe|54|6|4|0.864|
|Noisy original|32|0|32|0.632|
|Noisy probe|39|4|21|0.766|

Clean probe results ranged from 11 to 16 correct per 16-example fold. The weakest noisy fold had six correct versus eight for the original. The two scores share a forward pass but are never averaged together. Each score is averaged across usable speech sections separately. Application sections can differ in duration from the four-second experiment. Overall classification remains inconclusive.

The installed local probe uses coefficient SHA-256 prefix `da932c4f8127b916`. The API saves the secondary score and coefficient revision in report metadata. Earlier reports do not acquire a new score retroactively.

The windows share speakers and recordings. Treat these as four small grouped checks. Original and converted files can differ in processing, sample rate and compression. The model may learn those differences. Noise copies are paired stress tests. They add no independent samples. Other languages, codecs, generators and recording environments require independent evaluation.
