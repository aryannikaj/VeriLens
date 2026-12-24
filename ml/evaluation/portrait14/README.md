# Cropped portrait experiment

Local noncommercial research. [Dataset and upstream terms](https://huggingface.co/datasets/Eren8705/real-vs-ai-cropped-faces/tree/4d5ce02195f5b750af2b668facac899be382ed0c) apply. Real samples use the CelebA subset. Generated samples come from five byte ranges of the mixed fake archive. Source, compression and resolution may predict labels.

The frozen facial ViT supplies mean patch features at block six and the final class token. Logistic regression (C=0.1) learned from 100 photos and 100 generated crops. Only detected faces qualified. Seeded selection and SHA-256 deduplication prevent identical file overlap. Identities and near duplicates may overlap.

|At 0.50|Original correct|Portrait correct|
|---|---:|---:|
|First 100 held out, balanced|38|94|
|Same crops re-encoded at JPEG quality 75 after localization|41|93|
|Separate 100 tight crops, balanced|36|98|

The unrestricted candidate flagged all four real NASA photos and all four generated panels in the earlier pilot. After that check, eligibility was restricted to one detected face whose padded crop covers at least 80% of the image. The second check pooled the fake ranges because one lacked ten eligible unused crops. Two generated images were missed at 0.50. At the app's 0.20/0.80 thresholds, 97 decisions matched labels and three were inconclusive. These same-source results exclude localization failures. Independent testing and face-swap evaluation remain pending.

Only facial still images use this rule. The installed coefficient file is identified by its hash prefix. Without that file the original model runs. Reproduce from the root with evaluation dependencies. Regenerated coefficients stay in .local.

~~~powershell
backend/venv/Scripts/python.exe ml/evaluation/fetch_portraits.py
backend/venv/Scripts/python.exe ml/evaluation/portrait14.py
backend/venv/Scripts/python.exe ml/evaluation/check_portrait14.py
~~~

See [first split](scores.csv), [metrics](metrics.json) and [tight check](tight.csv). Labels 0 and 1 mean photograph and generated respectively.

## Medium face coverage on small images

The existing head now also runs when exactly one padded face covers 50% to under 80% of a still image with both sides at most 256 pixels. The large-image rule remains 80%. No weights or score thresholds changed.

Run `backend/venv/Scripts/python.exe ml/evaluation/medium_portraits.py` then repeat with `--confirm` after fetching all ranges above. The first sample excludes previously scored file hashes. The second excludes those and the first sample, and uses five other generated archive sections. Both use the same real photo collection. The planned 50 generated samples per batch were unavailable after filtering, so the scripts use eligible samples up to that cap.

The [first batch](medium.csv) had 50 real and 17 generated examples up to 512 pixels. The [second](confirm.csv) had 50 real and eight generated. At 0.50 the candidate missed five of eight generated examples in the second batch. All real examples were at most 214 pixels. Resizing the first batch's detected crops to 128 square and JPEG encoding at quality 75 increased candidate misses from one to six of 17. These observations informed the size restriction, so the following is exploratory and needs a new independent test.

|Eligible thumbnails at 0.50|Previous correct|Portrait correct|
|---|---:|---:|
|Real|7/100|96/100|
|Generated|13/14|13/14|

At the app's 0.20/0.80 cutoffs, the previous model had 13 correct, 84 incorrect and 17 inconclusive results. The portrait head had 103 correct, three incorrect and eight inconclusive. Only 14 generated examples qualified. Class imbalance, source artifacts, possible repeated identities and selection on successful face detection limit interpretation. These figures do not measure general image or video accuracy.
