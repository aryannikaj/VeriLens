# VeriLens AI · Placement interview guide

[Setup and API reference](README.md) · [Measured results and commands](PHASE12.md)

## A 60–90 second explanation

I built VeriLens AI because a single “real or fake” badge can hide what an automated tool actually inspected. My goal was to let someone upload content, see which checks ran and review the evidence later without keeping their original file.

The frontend uses React and TypeScript. FastAPI authenticates the user, validates the input and runs pretrained models locally with PyTorch. Four checkpoints support six workflows. For example, video analysis samples frames, selects the largest suitable face in each and averages the available facial scores. If no face is usable, it returns no score. A document can show separate text, image and metadata findings.

I store compact reports in PostgreSQL, where users can reopen their own results and see activity by date. I also tested failure handling, cleanup and cross-account access.

The most important result came from evaluation. Both original image models missed all four generated portraits in an eight-image pilot at a 0.50 cutoff. That small experiment showed why passing software tests cannot establish detection accuracy. I kept the limitations visible. My next step would be independent evaluation across identities and generators before choosing decision thresholds.

## Walk through one request

1. The user selects a video. React checks size and duration, shows a temporary preview and sends FormData through the [API client](frontend/src/services/api.ts). The browser sets the multipart boundary. Text instead uses JSON.
2. FastAPI matches the specific route before the generic fallback. The authentication dependency verifies the bearer token, resolves an active user and supplies the database session. The client never selects the owner.
3. The [video service](backend/app/services/video_detection_service.py) validates the upload, probes actual duration and samples frames. Shared inference capacity bounds simultaneous work. Temporary media is cleaned up on success and handled errors.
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
|Pillow, OpenCV, FFmpeg and Tesseract|Handle decoding, face location, media sampling and OCR locally. Each introduces limits such as missed faces, codec support or OCR errors.|

## Four checkpoints, six workflows

|Input|What to explain|
|---|---|
|Image|Pillow verifies and decodes still images, applies EXIF orientation and composites alpha over white. General mode uses the full image. Facial mode uses an OpenCV Haar cascade, maps detections back to original coordinates and pads the largest qualifying box by 20% by default. The selected image processor resizes and normalizes RGB input to 224 × 224. The face locator only chooses the region.|
|Video|ffprobe checks duration and stream properties. FFmpeg selects frames by time interval and preserves sampled timestamps. The service averages non-null facial scores and records skips. Different people can be selected across frames. No identity tracking, audio or temporal model is involved.|
|Speech|FFmpeg decodes mono audio at 16 kHz. Balanced, non-overlapping sections of at most 13 seconds avoid a tiny tail. The service skips very quiet sections and averages Wav2Vec2 synthetic-class scores. It cannot identify a speaker.|
|Text|Require 30 words containing letters and confident English identification. Tokenize without truncation, reserve space for special tokens and balance windows. RoBERTa scores the Fake label for each window. Weight by content token count. Training targeted GPT-2 output, so modern or paraphrased text may evade detection.|
|Document|A bounded worker extracts PDF or DOCX content. English OCR can recover scanned PDF text. Compare usable metadata dates and report issues such as modification before creation. Score eligible text and up to five embedded images separately. Ordinary editing and missing metadata do not establish forgery.|
|Screenshot|Use the general ViT plus bounded English OCR and eligible text scoring. Show dimensions, counts, status and warnings. A screenshot alone cannot verify a payment or conversation.|

## Interview questions and short answers

**What changed in speech detection?** I trained a separate logistic classifier on frozen Wav2Vec2 features. In four speaker-pair folds on DEEP-VOICE, it caught 28 of 32 converted excerpts at 0.50 and flagged six real ones. With added noise it caught only 11 conversions. These were correlated excerpts from eight speakers. [Evaluation details](ml/evaluation/kaggle/SPEECH.md).

**How many pretrained checkpoints support the six pages?** Four. Two vision classifiers handle whole images and faces. Speech and text each use one checkpoint. Document and screenshot reports reuse the general image and text models. Video reuses the facial model. Additional small classifiers use frozen features for selected portraits, voice conversions and video face swaps.

**Did the video changes help?** I trained a logistic classifier on 32 clips and tested on 18 clips with separate subject IDs. At an experimental 0.50 cutoff, correct predictions rose from 12 to 13. False alarms fell from five to three but missed fakes rose from one to two. I kept the scores separate because this small [video pilot](ml/evaluation/VIDEO.md) cannot establish a general improvement.

**What does a green readiness check prove?** The API could reach PostgreSQL. I check the component states separately and use a real sample to confirm inference. A cold checkpoint can show `not_loaded` before its first request.

**What did you build yourself?** I integrated pretrained checkpoints, preprocessing, authentication, reports and tests. I also trained a logistic classifier on frozen facial ViT features for [tight portraits](ml/evaluation/portrait14/README.md). It failed on wider photographs and has no independent accuracy estimate.

**How are accounts and reports related?** [Users](backend/app/models/user.py) have one preferences record and many analysis records. Each analysis can have multiple detection findings. The tables are `users`, `user_preferences`, `analysis_records` and `detection_findings`. Common fields include status, classification, model revision and timing. JSONB holds modality-specific details. Deleting an analysis cascades to findings.

**How does login work?** Argon2id verifies a stored password hash. The server issues an HS256 JWT with a UUID subject, issuer, audience, issue time, expiry and token ID. The default lifetime is 60 minutes. The client holds it in memory, so reload requires signing in again. Logout clears the client session. There is no server-side token revocation list. See [security code](backend/app/core/security.py).

**Can changing an analysis ID expose someone else's report?** The [repository](backend/app/repositories/analysis_repository.py) filters on both ID and owner for detail and deletion. An inaccessible record returns 404. The browser prints only the loaded report. Tests exercise two accounts.

**What are logits and scores?** Logits are raw classifier outputs. Softmax converts them to relative class scores summing to one. Each checkpoint's label mapping determines which output to report. A 0.90 score does not establish a 90% chance that the content is fake. Calibration would require representative held-out data.

**How do thresholds differ from evaluation?** New image reports use low (≤0.20), intermediate and high (≥0.80) signal bands by default. Image origin stays inconclusive. Standard facial mode reports a separate whole-image check when a face is scored. Scores are never averaged across models. The 0.50 cutoff in earlier experiments was for binary comparisons.

**When would a score be missing?** No suitable face, unsupported text or an unavailable component can leave a score null. Zero is a numerical output. Partial coverage means some checks were skipped or failed. A failed analysis is a processing status. Inconclusive describes the decision.

**Why weight text chunks?** Each content token should have equal influence on the aggregate. Sum each score multiplied by its chunk's token count, then divide by total content tokens. Scores do not attribute authorship to specific sentences.

**How do you handle untrusted uploads?** Check sizes and actual formats on the server, bound decoded pixels and durations, limit document expansion and use subprocess timeouts. Release temporary files after processing. The application retains filenames and report metadata, so I would use non-sensitive samples for a demo.

**What happens on overload or timeout?** A shared per-process semaphore limits inference. A busy detector can return 503. Client cancellation ends the wait and a server request may still finish. I would check history before retrying.

**What does the evaluation show?** The fixed test-only pilot used four NASA/Bill Ingalls photos and four generated panels from one sheet. Rows below use synthetic as positive. The first two counts describe real photos, the next two describe generated portraits.

|At 0.50|TN|FP|FN|TP|Accuracy|ROC-AUC|App inconclusive|
|---|---:|---:|---:|---:|---:|---:|---:|
|General|4|0|4|0|50%|0.6875|0%|
|Facial|3|1|4|0|37.5%|0.1875|12.5%|

**How do you explain the metrics?** Precision is the share of positive predictions that are correct. Recall is the share of actual positives detected. F1 is their harmonic mean. Both models had zero recall and F1. General precision was undefined because it made no positive predictions and was exported as zero. Facial precision was zero. False-positive rates were 0% and 25%, and both false-negative rates were 100%. ROC-AUC measures ranking across thresholds. The general model could rank some generated scores above real scores while still placing all eight below 0.50. Coverage measures how often the app made a decision, regardless of correctness.

**How would you improve the evidence?** The generated samples share one batch and the pilot was reused. JPEG compression changed four facial labels. I would keep related identities, videos, source passages and edits together, tune on a development split and test once on untouched sources. Video and speech have small pilot results. Broader validation and independent text, document and screenshot benchmarks remain open.

**What testing can you defend?** Phase 12 recorded 132 ordinary backend checks, six separate real-model smoke checks and a passing Chrome workflow. These covered real requests, ownership, saved data, failure handling and cleanup. Controlled error tests use doubles. Functional checks cannot establish model quality.

## Five-minute demonstration

1. **Before presenting** — use the [startup steps](README.md), confirm database connectivity and check component states. Keep the included image and a non-sensitive English paragraph ready. Allow time for the first model load.
2. **Account and image** — sign in to a demo account. Choose Image → Facial Deepfake Detection and use `ml/datasets/image/NHQ202604090002.jpg`, credited to NASA/Bill Ingalls. Explain the selected crop, actual score and pilot warning. Avoid promising a particular result.
3. **Show abstention** — open Text Detection and submit “This example is deliberately short.” Show the missing score and the saved reason. Then try the passage below. Explain why an eligible passage can receive a score and still be inconclusive.

   > Every Tuesday, the library opens early so students can return books before class. Volunteers sort the returns by subject, check the shelves for misplaced titles and prepare a short list of new arrivals for the front desk.

   This is an illustrative demo input. Its score has not been measured. Read the result on screen.
4. **Review** — open History → Details for the image. Point out the UTC timestamp, model revision and coordinates. Use Print / Save PDF to preview the report and cancel if no copy is needed.
5. **Compare** — open Analytics, change the date range and distinguish completed, classified, inconclusive and failed counts. Finish with the [pilot report](PHASE12.md) and one limitation you would address next.

If asked for another workflow, use the local authorized fixtures only when present. The Phase 12 commands identify the speech, video, PDF and screenshot paths. An image encoded as a video tests frame processing only.
