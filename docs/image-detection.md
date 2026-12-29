# Image detection

> Historical notes. For current setup, supported features and commands, use the [project README](../README.md).

**Experimental. Both classifiers missed all four generated portraits at a binary threshold of 0.50.** A low score cannot establish authenticity. This is a working local inference and evaluation project. It is unsuitable for decisions about a person's identity, credibility or conduct.

## Run on this Windows machine

The project already has a Python 3.11 environment, downloaded weights and a local database. Check PostgreSQL with the first command. Start it only if stopped. See [database setup](accounts.md) for a fresh environment. Do not recreate an existing database.

```powershell
cd "D:\VeriLens AI"
.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data status
# Only when stopped
.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data -l .\.local\postgres.log start
```

For a fresh installation, configure backend/.env first. In backend run the following with the project virtual environment. The evaluation requirements include the runtime file. The downloader uses Windows curl.exe over HTTPS and reads only four pinned files per repository. Existing matching files are reused. It requires internet only for missing or changed artifacts. Default snapshots live in backend/model_weights/image/general and backend/model_weights/image/facial, excluded from Git. If overriding model paths, copy the verified directories to those paths.

```powershell
cd "D:\VeriLens AI\backend"
.\venv\Scripts\python.exe -m pip install -r requirements-evaluation.txt
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe scripts\download_image_models.py
.\venv\Scripts\python.exe -m alembic upgrade head
```

Start the API and frontend in separate terminals when they are not already running.

```powershell
cd "D:\VeriLens AI\backend"
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --reload-dir app --port 8000
```

```powershell
cd "D:\VeriLens AI\frontend"
# On a fresh checkout run npm.cmd ci first
npm.cmd run dev -- --host 127.0.0.1 --port 5180
```

Open [Image Detection](http://127.0.0.1:5180/detect/image), sign in and choose a mode. Account registration is available on /register. A first request may take longer because of model loading. The remaining five detection modules are unavailable.

## Models and attribution

| Mode | Published checkpoint | Revision | Positive class | Other class |
|---|---|---|---|---|
| Full image | [dima806/ai_vs_human_generated_image_detection](https://huggingface.co/dima806/ai_vs_human_generated_image_detection/tree/341594f2b003d185db789becf48a2286c177b926) | 341594f2b003d185db789becf48a2286c177b926 | 1 AI-generated | 0 human |
| Facial | [shunda012/vit-deepfake-detector](https://huggingface.co/shunda012/vit-deepfake-detector/tree/2e4603843cfc4f3458cfe3f672cdb22869c89a3e) | 2e4603843cfc4f3458cfe3f672cdb22869c89a3e | 0 fake | 1 real |

Both model cards declare Apache-2.0. Each model.safetensors weighs 343,223,968 bytes. The [manifest](../backend/app/detectors/image/manifest.json) records SHA-256 digests for the weights, README, model and processor configs. The downloader verifies each digest before installation. The loader verifies again, restricts loading to local safetensors and built-in ViT classes with remote code disabled, checks loading diagnostics, labels and processor size, and caches one model per mode under a lock. It never downloads on a request.

The authors performed transfer learning by adapting existing vision models for binary classification. The general model card warns about drift as generators improve. The facial author describes LoRA fine-tuning using a subset of DeepFakeFace that includes synthesis and editing. The project did not train these checkpoints. VeriLens implements acquisition, verification, safe input handling, region selection, inference, reporting, storage, testing and evaluation.

A fully generated image can contain no face at all. A facial edit can occupy only part of an otherwise ordinary photograph. The two classifiers therefore use different regions and their scores are never averaged. The facial classifier cannot determine which editing technique was used. It does not recognize or identify people.

## Processing and interpretation

1. Verify an active JWT user before parsing the multipart body. Apply the request limit, extension, MIME, signature and actual file-size checks. Accept still JPG, JPEG, PNG and WebP up to 10 MiB. Pillow verifies the container, decodes pixels, rejects animation, limits area to 20 million pixels and each side to 32,768 pixels, corrects EXIF orientation and composites transparency on white. The RGB data contains no original metadata.
2. In general mode, process the full image. In facial mode, run OpenCV's frontal Haar cascade on a grayscale view bounded to 1,280 pixels on the long side. Reproject detected edges to oriented source coordinates. Reject faces smaller than 48 pixels. Select only the largest candidate and pad by 20% on each side, clipped to image edges. The displayed box uses left, top, right and bottom coordinates with the right and bottom edges exclusive. It is a crop indicator. False matches, missed profiles, occlusion, poor lighting and small faces can affect the result. No suitable face produces an inconclusive report with null score, zero analyzed faces and no classifier forward pass.
3. Each checkpoint's ViT processor applies its own resizing and normalization. Here both produce one float32 RGB tensor of shape [1,3,224,224], rescaled by 1/255 with channel means and standard deviations of 0.5. A Vision Transformer converts 16 by 16 pixel patches into a sequence of tokens. Self-attention mixes information across patches. The classification head produces two logits. In evaluation and inference modes, softmax converts these to two relative class scores summing to one. The positive index comes from the verified mapping. Neither score is calibrated.
4. Whole-image mode uses 0.25 and 0.90. Facial mode uses 0.20 and 0.80. Scores at or below the lower cutoff return authentic. Scores at or above the upper cutoff return synthetic. The middle range is inconclusive. These are preliminary settings. No tuning was performed on test samples. The model's raw top label can differ from the application's abstaining decision.
5. Evidence lists actual decoding, geometry, region and threshold observations. Metadata presence never determines classification. No attention maps or speculative forensic artifacts are shown.

Use backend/.env to set IMAGE_SCORE_LOW_THRESHOLD, IMAGE_SCORE_HIGH_THRESHOLD, FACIAL_SCORE_LOW_THRESHOLD and FACIAL_SCORE_HIGH_THRESHOLD independently. IMAGE_FACE_PADDING, IMAGE_MIN_FACE_PIXELS, MAX_IMAGE_SIZE_MB, MAX_IMAGE_PIXELS and IMAGE_MAX_CONCURRENT_INFERENCES control input and resource limits. The default is one concurrent image task per process. The worker thread releases its slot on every exit. There is no background queue.

MODEL_DEVICE defaults to cpu. auto uses CUDA only when PyTorch reports it available. An explicit cuda request on an unsupported installation returns 503 with instructions to use CPU. Only CPU was tested. MODEL_OFFLINE_MODE=true sets the Hub offline flag. Even if false, model requests remain local-only. Restart after changes. The pinned OpenCV 4.13 build includes the Haar XML missing from the initially resolved 5.x Windows package.

## API and persistence

Use [Swagger](http://localhost:8000/docs) to log in, authorize with the bearer token and try **POST /api/v1/detect/image**. Supply multipart field file and optional mode general (default) or facial. Do not set the multipart boundary by hand. In PowerShell 7, with the authenticated $headers from [Phase 3](accounts.md), run from the project root.

```powershell
$form = @{ file=Get-Item ".\ml\datasets\image\NHQ202604090002.jpg"; mode="facial" }
Invoke-RestMethod http://localhost:8000/api/v1/detect/image -Method Post -Headers $headers -Form $form
```

The envelope returns an analysis UUID, actual classification, model_score, synthetic_score, other_class_score, raw label, uncalibrated score type, mode, region, model name, revision, architecture, device, technical image details, thresholds, findings, limitations, UTC creation time and timing. The forward-pass measurement includes score extraction. Processing time includes validation and lazy loading through report preparation. X-Process-Time-Ms also covers authentication, form parsing and persistence.

Missing authentication returns 401. Invalid data can return 400, 413, 415 or 422. A busy slot, unavailable checkpoint, failed inference or unavailable database returns 503 with a specific error code. Wait before retrying busy requests. For missing files run the downloader. GET /api/v1/detect/modules and /api/v1/health/ready expose per-mode states. A fresh process reports not_loaded until first use. Other states include not_downloaded, loading, ready and unavailable. GET /health under the API prefix checks only liveness. Public /validate/image remains a signature-only preliminary check and never counts as a scan.

The existing PostgreSQL schema accommodates the reports without another migration. Only after validation and model initialization succeeds does an owned processing row get committed. Completion writes the observations and structured metadata transactionally. Exceptions after creation attempt to mark the row failed with a sanitized reason and null score. Only completed records contribute to scan totals, daily activity and distributions. Completed no-face checks count as inconclusive. Failed attempts are counted separately. Reports can be reopened in History after login. The local API receives the original, uses temporary storage during processing and closes the upload. No image or crop is retained in history. The filename is retained and can itself contain identifying information. Deleting an owned report also deletes its findings.

## Reproduce checks

From the project root, using the configured isolated PostgreSQL database for tests, run these commands. The notebook uses the same backend environment and local files. Open it in a notebook editor with that Python interpreter.

```powershell
cd "D:\VeriLens AI"
backend\venv\Scripts\python.exe backend\scripts\verify_image_models.py
backend\venv\Scripts\python.exe ml\evaluation\image\evaluate.py
cd backend
.\venv\Scripts\python.exe -m pytest -v
cd ..\frontend
npm.cmd run typecheck
npm.cmd run build
npm.cmd run smoke
```

The smoke script creates two temporary accounts on the isolated test server and removes them. The offline model check uses one NASA portrait and runs four times per mode. The [recorded benchmark](../ml/evaluation/image/benchmark.json) measured 227.14 ms general and 331.72 ms facial median for the last three passes, excluding decoding and database writes. Initial loading took about 12.06 seconds for the first model including imports and 0.54 seconds for the second in the same process. Times vary by machine and load.

## Pilot evaluation

[Dataset manifest](../ml/evaluation/image/evaluation_config.json) · [General report](../ml/evaluation/image/results/general/evaluation_report.md) · [Facial report](../ml/evaluation/image/results/facial/evaluation_report.md) · [Experiment notebook](../ml/notebooks/image_model_experiments.ipynb)

Four April 2026 NASA/Bill Ingalls photographs and four panels of a single newly generated portrait sheet were used for a fixed test only. See [dataset notes](../ml/datasets/image/README.md). Both source sets postdate the model revisions. Familiar identities, backgrounds and training methods cannot be ruled out. Different compression and framing are confounders. The test contains no verified face swaps or inpainted faces. It cannot support a broad reliability claim. The suggested 200 samples per task, multiple generators and independent real manipulation benchmark remain pending.

| Baseline metric | General | Facial |
|---|---:|---:|
| Images scored | 8 | 8 |
| Binary accuracy at 0.50 | 50% | 37.5% |
| Precision, recall and F1 | 0, 0, 0 | 0, 0, 0 |
| ROC-AUC | 0.6875 | 0.1875 |
| False positives / negatives | 0 / 4 | 1 / 4 |
| False positive rate | 0% | 25% |
| False negative rate | 100% | 100% |
| Application coverage | 100% | 87.5% |
| Application inconclusive rate | 0% | 12.5% |
| Correct among decided | 4/8 | 3/7 |

Accuracy counts correct decisions. Precision measures how many positive calls were correct, recall how many generated examples were found, and F1 their harmonic mean. Zero divisions use zero. ROC-AUC measures ranking across thresholds. Confusion matrices have true classes in rows and predicted classes in columns. Binary metrics exclude null scores. Selective coverage counts non-inconclusive decisions over all inputs, and selective accuracy uses only decided cases.

The whole-image detector never predicted synthetic at the binary cutoff on this set. The facial classifier incorrectly flagged a real photo and gave three of the synthetic panels the application's low-score label. One synthetic panel was inconclusive. JPEG quality 65 changed the facial binary result from 3/8 to 5/8. A center crop caused a missed face. Such changes show sensitivity to ordinary transformations. The paired variants are not extra independent observations. The evaluation script writes metrics.json, predictions.csv, confusion_matrix.png, roc_curve.png and evaluation_report.md separately for each mode.

For a larger follow-up, obtain licensed samples covering different generators, identities and actual manipulation methods. Keep source identities, near-duplicates and original videos in a single split. Select thresholds on a development split before evaluating a separate held-out set. Do not retune on this pilot and report it as an independent test.
