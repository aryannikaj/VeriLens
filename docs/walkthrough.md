# VeriLens AI · Project walkthrough

[Setup and API reference](../README.md) · [Measured results and commands](evaluation.md)

## Overview

I built VeriLens AI because a single “real or fake” badge can hide what an automated tool actually inspected. My goal was to let someone upload content, see which checks ran and review the evidence later without keeping their original file.

React and TypeScript handle image, video and text submissions. FastAPI authenticates users, validates inputs and runs local PyTorch classifiers.

I store compact reports in PostgreSQL, where users can reopen their own results and see activity by date. I also tested failure handling, cleanup and cross-account access.

The most important result came from evaluation. Both original image models missed all four generated portraits in an eight-image pilot at a 0.50 cutoff. That small experiment showed why passing software tests cannot establish detection accuracy. I kept the limitations visible. My next step would be independent evaluation across identities and generators before choosing decision thresholds.

## Walk through one request

1. The user selects a video. React checks size and duration, shows a temporary preview and sends FormData through the [API client](../frontend/src/services/api.ts). The browser sets the multipart boundary. Text instead uses JSON.
2. FastAPI matches the specific route before the generic fallback. The authentication dependency verifies the bearer token, resolves an active user and supplies the database session. The client never selects the owner.
3. The [video service](../backend/app/services/video_detection_service.py) validates the upload, probes actual duration and samples frames. Shared inference capacity bounds simultaneous work. Temporary media is cleaned up on success and handled errors.
4. The service records scores, timestamps, coverage and limitations. A validation rejection may leave no history entry. A processing failure can be stored as failed. A completed report can be inconclusive.
5. History loads the saved record using its ID and owner. Printing uses this report in the browser. Analytics queries group records in PostgreSQL using UTC creation dates.

## Why these technologies?

|Choice|Reason and tradeoff|
|---|---|
|React, TypeScript and Vite|Shared upload and report components with typed modality-specific responses. Runtime validation still belongs on the server.|
|Tailwind and Recharts|Reusable styling and charts from aggregated API data. Empty accounts show zero counts.|
|FastAPI and Pydantic|Python inference and input schemas share one application. OpenAPI makes the routes inspectable. CPU work still takes time.|
|PostgreSQL, SQLAlchemy and Alembic|Foreign keys and transactions protect record relationships. JSONB accommodates different evidence shapes. Migrations track schema changes.|
|PyTorch and Transformers|Load pinned pretrained classifiers and their processors locally. Evaluation mode and inference mode avoid training behavior and gradient tracking. Weights consume memory and first use is slower.|
|Pillow, OpenCV and FFmpeg|Decode images, locate faces and sample video frames locally.|

## Three detection workflows

|Input|What to explain|
|---|---|
|Image|Pillow verifies and decodes still images, applies EXIF orientation and composites alpha over white. General mode uses the full image. Facial mode uses an OpenCV Haar cascade, maps detections back to original coordinates and pads the largest qualifying box by 20% by default. The selected image processor resizes and normalizes RGB input to 224 × 224. The face locator only chooses the region.|
|Video|FFprobe validates duration. FFmpeg samples up to ten frames. Whole-frame and optional facial scores are aggregated separately with medians.|
|Text|Require 30 words containing letters and confident English identification. Tokenize without truncation, reserve space for special tokens and balance windows. ModernBERT scores the AI label after temperature scaling. Weight by content token count. The API preloads the detector on CPU. Unfamiliar generators and edits can mislead it.|

## Interview questions and short answers



**Did the video changes help?** I trained a logistic classifier on 32 clips and tested on 18 clips with separate subject IDs. At an experimental 0.50 cutoff, correct predictions rose from 12 to 13. False alarms fell from five to three but missed fakes rose from one to two. I kept the scores separate because this small [video pilot](../ml/evaluation/VIDEO.md) cannot establish a general improvement.

**What does a green readiness check prove?** The API could reach PostgreSQL. I check the component states separately and use a real sample to confirm inference. A cold checkpoint can show `not_loaded` before its first request.

**What did you build yourself?** I integrated pretrained checkpoints, preprocessing, authentication, reports and tests. I also trained a logistic classifier on frozen facial ViT features for [tight portraits](../ml/evaluation/portrait14/README.md). It failed on wider photographs and has no independent accuracy estimate.

**How are accounts and reports related?** [Users](../backend/app/models/user.py) have one preferences record and many analysis records. Each analysis can have multiple detection findings. The tables are `users`, `user_preferences`, `analysis_records` and `detection_findings`. Common fields include status, classification, model revision and timing. JSONB holds modality-specific details. Deleting an analysis cascades to findings.

**How does login work?** Argon2id verifies a stored password hash. The server issues an HS256 JWT with a UUID subject, issuer, audience, issue time, expiry and token ID. The default lifetime is 60 minutes. The client holds it in memory, so reload requires signing in again. Logout clears the client session. There is no server-side token revocation list. See [security code](../backend/app/core/security.py).

**Can changing an analysis ID expose someone else's report?** The [repository](../backend/app/repositories/analysis_repository.py) filters on both ID and owner for detail and deletion. An inaccessible record returns 404. The browser prints only the loaded report. Tests exercise two accounts.

**What are logits and scores?** Logits are raw classifier outputs. Softmax converts them to relative class scores summing to one. Each checkpoint's label mapping determines which output to report. A 0.90 score does not establish a 90% chance that the content is fake. Calibration would require representative held-out data.

**How do thresholds differ from evaluation?** Whole-image cutoffs are 0.25 and 0.90. Facial cutoffs are 0.20 and 0.80. New image reports map low to authentic and high to synthetic. Intermediate or missing scores stay inconclusive. These labels cannot verify origin. Standard facial mode reports a separate whole-image check when a face is scored. Scores are never averaged across models. The 0.50 cutoff in earlier experiments was for binary comparisons.

**When would a score be missing?** No suitable face, unsupported text or an unavailable component can leave a score null. Zero is a numerical output. Partial coverage means some checks were skipped or failed. A failed analysis is a processing status. Inconclusive describes the decision.

**Why weight text chunks?** Each content token should have equal influence on the aggregate. Sum each score multiplied by its chunk's token count, then divide by total content tokens. Scores do not attribute authorship to specific sentences.

**How do you handle uploads?** Check actual formats, sizes, durations and pixel counts, limit subprocess time and remove temporary files.

**What happens on overload or timeout?** A shared per-process semaphore limits inference. A busy detector can return 503. Client cancellation ends the wait and a server request may still finish. I would check history before retrying.

**What does the evaluation show?** The fixed test-only pilot used four NASA/Bill Ingalls photos and four generated panels from one sheet. Rows below use synthetic as positive. The first two counts describe real photos, the next two describe generated portraits.

|At 0.50|TN|FP|FN|TP|Accuracy|ROC-AUC|App inconclusive|
|---|---:|---:|---:|---:|---:|---:|---:|
|General|4|0|4|0|50%|0.6875|0%|
|Facial|3|1|4|0|37.5%|0.1875|12.5%|

**How do you explain the metrics?** Precision is the share of positive predictions that are correct. Recall is the share of actual positives detected. F1 is their harmonic mean. Both models had zero recall and F1. General precision was undefined because it made no positive predictions and was exported as zero. Facial precision was zero. False-positive rates were 0% and 25%, and both false-negative rates were 100%. ROC-AUC measures ranking across thresholds. The general model could rank some generated scores above real scores while still placing all eight below 0.50. Coverage measures how often the app made a decision, regardless of correctness.



## Five-minute demonstration

1. **Before presenting** — use the [startup steps](../README.md), confirm database connectivity and check component states. Keep the included image and a non-sensitive English paragraph ready. Allow time for the first model load.
2. **Account and image** — sign in to a demo account. Choose Image → Facial Deepfake Detection and use `ml/datasets/image/NHQ202604090002.jpg`, credited to NASA/Bill Ingalls. Explain the selected crop, actual score and pilot warning. Avoid promising a particular result.
3. **Show abstention** — open Text Detection and submit “This example is deliberately short.” Show the missing score and the saved reason. Then try the passage below. Explain why an eligible passage can receive a score and still be inconclusive.

   > Every Tuesday, the library opens early so students can return books before class. Volunteers sort the returns by subject, check the shelves for misplaced titles and prepare a short list of new arrivals for the front desk.

   This is an illustrative demo input. Its score has not been measured. Read the result on screen.
4. **Review** — open History → Details for the image. Point out the UTC timestamp, model revision and coordinates. Use Print / Save PDF to preview the report and cancel if no copy is needed.
5. **Compare** — open Analytics, change the date range and distinguish completed, classified, inconclusive and failed counts. Finish with the [pilot report](evaluation.md) and one limitation you would address next.

