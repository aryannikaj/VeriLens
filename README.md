# VeriLens AI

**Whole-image update** — [SigLIP comparison and limitations](ml/evaluation/GENERAL.md). Reports distinguish low, intermediate and high AI-generation signals. Image origin remains inconclusive.

**Video update** — new video reports show an experimental [face-swap score](ml/evaluation/VIDEO.md) alongside the original mean facial score when the local coefficients and suitable faces are available. The pilot showed fewer false alarms and more missed manipulations. Both scores are uncalibrated and the verdict remains inconclusive.

**Speech update** — new audio reports include a separate experimental [voice conversion score](ml/evaluation/kaggle/SPEECH.md) when the local coefficients are present. Both speech scores are uncalibrated. The original synthetic speech score remains the primary field for compatibility.

**Optional face crop experiment** — in Image → Facial Deepfake Detection, select the 256 × 256 classifier for already cropped faces. The API accepts multipart mode `facial_crop` and records facial reports with model ID `VeriLens/face16`. [Dataset checks, measurements and reproduction](ml/evaluation/kaggle/README.md).

**Portrait update** — [results and limitations](ml/evaluation/portrait14/README.md). Facial image mode uses an additional locally trained classifier for tight single-face crops and selected small portraits. The eight-image pilot below describes the original checkpoints.

VeriLens lets a signed-in user inspect an image, video, speech recording, English passage, document or screenshot using local models. The report shows what was examined, what was skipped and which scores were recorded. Use it for learning and exploratory review. It cannot verify an identity, author, payment, signature or event.

**The central finding:** at a fixed 0.50 evaluation cutoff, both original image models missed all four generated portraits in a small pilot. A low score is weak evidence. Read the [evaluation](PHASE12.md) before interpreting a result.

[Interview guide and demo](INTERVIEW.md) · [Saved reports](PHASE11.md) · [Test commands and evaluation](PHASE12.md)

## What works

**Implemented** — registration, login, profile and theme settings, six authenticated workflows, local previews, input validation, scoped history, report deletion, browser printing with Save as PDF where supported, and database-backed activity and distribution charts. Dashboard counts are all-time with seven days of activity. Analytics uses inclusive UTC calendar dates over 7, 14 or 30 days.

|Workflow and guide|Default input limits|What the result covers|
|---|---|---|
|[Image](PHASE4.md)|JPG/JPEG, PNG, WebP, 10 MiB|Whole image or largest suitable face. Standard facial mode also checks the whole image when a face is scored. The dedicated crop mode scores only the face. No suitable face gives a null facial score.|
|[Video](PHASE5.md)|MP4/WebM, 50 MiB, 20 s|Up to 10 sampled frames. Mean of usable largest-face scores with timestamps. Other faces, motion and audio are excluded.|
|[Speech](PHASE6.md)|PCM WAV/MP3/FLAC, 10 MiB, 2.5–30 s|Mean of usable section scores. English speech training. Silence can be rejected.|
|[Text](PHASE7.md)|5,000 words and 50,000 characters|English, at least 30 words containing letters for scoring. Token-weighted chunk scores from a GPT-2 output detector.|
|[Document](PHASE8.md)|PDF/DOCX, 20 MiB, PDF up to 10 pages|Metadata checks, eligible text, up to five embedded images, optional OCR on scanned PDF pages. DOCX page counts unavailable.|
|[Screenshot](PHASE9.md)|Same formats and limits as image|Whole image and eligible OCR text scored separately. No transaction verification.|

Still images are limited to 20 million decoded pixels and 32,768 pixels per side. Animation is rejected. A supported container can still have an unsupported codec. Try H.264 MP4 or VP9 WebM. The UI uses the default limits. Keep it aligned if changing backend settings.

**Partial or experimental** — optional OCR and individual component failures can leave gaps in document and screenshot reports. A completed request can have partial coverage. New reports for all workflows return an inconclusive overall classification even when scores are available. Image thresholds are preliminary. Scores are uncalibrated.

**Planned improvements** — collect independent labeled datasets, separate related sources and identities across splits, validate thresholds on development data, then measure results on untouched test data. Review error rates across generators, languages and compression levels before expanding claims.

## Architecture

~~~mermaid
flowchart TD
  UI[React and TypeScript] -->|JWT plus multipart or JSON| API[FastAPI routes and Pydantic validation]
  API --> S[Analysis services and shared inference slot]
  API -->|Accounts, history, analytics| DB[(PostgreSQL)]
  S -->|SQLAlchemy records and findings| DB
  S --> I[Image]
  S --> V[Video sampling]
  S --> A[Speech]
  S --> T[English text]
  S --> D[Document extraction]
  S --> C[Screenshot]
  I --> G[General SigLIP]
  I --> F[Face locator and facial ViT]
  V --> F
  A --> W[Wav2Vec2]
  T --> R[RoBERTa]
  D --> G
  C --> G
  D -->|Extracted text or OCR| R
  C -->|OCR text| R
~~~

- **Browser** — React 19, TypeScript, Vite, React Router, Tailwind CSS, Lucide and Recharts. The shared Fetch client passes the in-memory JWT and supports cancellation. Stopping a wait may leave the server processing the request.
- **API** — Python 3.11, FastAPI, Uvicorn, Pydantic Settings, SQLAlchemy, psycopg and Alembic. PyJWT handles signed access tokens and Argon2id hashes passwords. PostgreSQL stores relational records and JSONB evidence. Queries filter by authenticated owner.
- **Inference** — PyTorch, Transformers, safetensors and NumPy. Pillow and OpenCV handle images, FFmpeg and ffprobe handle media, langdetect screens text, and PyMuPDF, python-docx, defusedxml and optional English Tesseract OCR handle document content. Models load on demand and are cached per process. CPU is the default. The default shared inference limit is one. A busy detector can return HTTP 503.
- **Verification** — pytest with FastAPI TestClient and an isolated PostgreSQL database, Playwright Core with installed Chrome, scikit-learn and Matplotlib for offline image evaluation.

## Windows PowerShell

### Machine check

No required runtime package or executable was found missing in the checked Windows workspace. Several commands need explicit paths here. A fresh installation on another PC remains untested.

|Component|Verified locally|How to use it here|
|---|---|---|
|Python|3.11.15, all pinned runtime and evaluation package versions matched|Use `backend/venv/Scripts/python.exe`. The Windows launcher could not resolve `py -3.11`.|
|Frontend|Node 22.12.0, npm 10.9.0, project dependencies and Chrome present|Run npm scripts inside `frontend`. Chrome is used for browser tests.|
|Database|PostgreSQL 17.12, database connected, Alembic at `28c701c528f1`|Use `.local/pgsql/bin/psql.exe` and `pg_ctl.exe` from that folder.|
|Media|FFmpeg and ffprobe 9.1|The backend uses the project-local folder shown below.|
|OCR|Tesseract 5.5.6 with English data and pytesseract|Use the executable under `C:\Program Files\Tesseract-OCR`.|
|Models|Four local snapshots passed the manifest hash checks|Existing matching files are reused. Model loading is lazy.|

PowerShell did not find `psql`, `ffmpeg`, `ffprobe` or `tesseract` on PATH. The paths above work without changing PATH. For exact packages see [backend requirements](backend/requirements.txt), [evaluation requirements](backend/requirements-evaluation.txt), [frontend scripts and packages](frontend/package.json) and the [npm lockfile](frontend/package-lock.json).

### Start this configured workspace

Run each block from the repository root in its own PowerShell window. Skip services already running. The existing local PostgreSQL cluster is under `.local/data`. The following start command applies only to that initialized cluster. This workspace uses `FFMPEG_DIR=../.local/ffmpeg/ffmpeg-9.1-essentials_build/bin` relative to `backend`.

~~~powershell
.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data status
# Only if that cluster is stopped
.\.local\pgsql\bin\pg_ctl.exe -D .\.local\data -l .\.local\postgres.log start
~~~

~~~powershell
Set-Location backend
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
Set-Location frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5180
~~~

Open [VeriLens](http://127.0.0.1:5180/) and register or sign in. Check [API docs](http://127.0.0.1:8000/docs), [database readiness](http://127.0.0.1:8000/api/v1/health/ready) and [module state](http://127.0.0.1:8000/api/v1/detect/modules). Readiness HTTP 200 confirms database connectivity. A cold model can show `not_loaded` and document status can show `partial` until its components load. Inspect individual modes and run a real analysis to verify inference. Ctrl+C stops each application server.

### Fresh machine or checkout

Copying the source does not install the machine-specific tools or initialize a database. The following instructions assume a new working directory and a local PostgreSQL server on port 5432.

1. Install 64-bit Python 3.11 with pip, Node 22.12 with npm, and PostgreSQL with psql. Ensure curl.exe is available for model downloads. Install Chrome for browser tests. Provide both ffmpeg.exe and ffprobe.exe for video and speech. Add their folder to PATH or configure `FFMPEG_DIR`. English OCR is optional for the app but needed for full OCR tests. The Python wrapper alone is insufficient. The [document guide](PHASE8.md) lists the Windows installation command. Check executable paths after installation.

~~~powershell
node --version
npm.cmd --version
# When tools are on PATH
ffmpeg.exe -version
ffprobe.exe -version
# Adjust for the installed location
& 'C:\Program Files\Tesseract-OCR\tesseract.exe' --version
& 'C:\Program Files\Tesseract-OCR\tesseract.exe' --list-langs
~~~

2. Start PostgreSQL. In an administrator psql session on a **new** installation, create the missing roles and databases. Use different strong passwords. Skip existing resources. The isolated test database and user names are enforced by the tests.

~~~sql
CREATE ROLE verilens_user LOGIN;
\password verilens_user
CREATE DATABASE verilens_db OWNER verilens_user;
REVOKE CONNECT ON DATABASE verilens_db FROM PUBLIC;
CREATE ROLE verilens_test_user LOGIN;
\password verilens_test_user
CREATE DATABASE verilens_test OWNER verilens_test_user;
REVOKE CONNECT ON DATABASE verilens_test FROM PUBLIC;
~~~

3. From the root, create missing environments. Replace the Python path with your installed interpreter. The evaluation requirements include runtime requirements. Use `requirements.txt` alone if skipping evaluation. Run `npm ci` only when installing a clean dependency tree.

~~~powershell
Set-Location backend
$python = 'C:\path\to\Python311\python.exe'
& $python -V
& $python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-evaluation.txt
.\venv\Scripts\python.exe -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Set-Location ..\frontend
npm.cmd ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
~~~

4. Edit `backend/.env`. Replace the placeholders, percent-encode password characters in URLs and keep secrets private. Generate the JWT key locally with `.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"` from backend. The sample origins use port 5173, so update them for 5180. Uncomment tool settings only as needed and replace example paths.

~~~dotenv
DATABASE_URL=postgresql+psycopg://verilens_user:ENCODED_PASSWORD@127.0.0.1:5432/verilens_db
TEST_DATABASE_URL=postgresql+psycopg://verilens_test_user:OTHER_ENCODED_PASSWORD@127.0.0.1:5432/verilens_test
JWT_SECRET_KEY=REPLACE_WITH_GENERATED_SECRET
ALLOWED_ORIGINS=["http://127.0.0.1:5180"]
MODEL_DEVICE=cpu
MODEL_OFFLINE_MODE=true
# FFMPEG_DIR=C:/ffmpeg/bin
# TESSERACT_CMD=C:/Program Files/Tesseract-OCR/tesseract.exe
~~~

In `frontend/.env` set `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`. Only put public configuration in Vite variables. Restart the servers after changes.

5. Download the model snapshots from the repository root. Initial downloads need internet. The scripts reuse matching files and verify SHA-256 hashes. Then run the migration and application commands above using your running PostgreSQL instance.

~~~powershell
Set-Location backend
.\venv\Scripts\python.exe scripts\download_image_models.py
.\venv\Scripts\python.exe scripts\download_audio_model.py
.\venv\Scripts\python.exe scripts\download_text_model.py
~~~

## Local models

The license column transcribes each pinned model card. See the [image](backend/app/detectors/image/manifest.json), [speech](backend/app/detectors/audio/manifest.json) and [text](backend/app/detectors/text/manifest.json) manifests. Paths below are relative to `backend/model_weights`.

|Folder|Hugging Face ID|Revision|Card license|
|---|---|---|---|
|image/general|Ateeqq/ai-vs-human-image-detector|`60e82406916921b823616bee33397baab38af3f0`|Apache-2.0|
|image/facial|shunda012/vit-deepfake-detector|`2e4603843cfc4f3458cfe3f672cdb22869c89a3e`|Apache-2.0|
|audio|garystafford/wav2vec2-deepfake-voice-detector|`c66306024a7ede0be291e9c4558b37634782dc4e`|Apache-2.0|
|text|openai-community/roberta-base-openai-detector|`6cba99c003b711c7fe94f8a3aa2be35a792cb6fa`|MIT|

## API overview

The [browser router](frontend/src/main.tsx) serves public pages at `/`, `/register` and `/login`. After sign-in, use `/dashboard`, `/detect/{kind}`, `/history`, `/analytics` and `/settings`. The browser's detection pages submit to the API routes below.

Paths below use `/api/v1`. The unprefixed `GET /` returns API information. Protected requests use `Authorization: Bearer <access_token>`.

|Access|Method and path|Purpose|
|---|---|---|
|Public|GET `/health`, `/health/ready`, `/detect/modules`|Process, database and component checks|
|Public|POST `/auth/register`, `/auth/login`|JSON email and password, plus full_name for registration|
|Public|POST `/validate/{kind}`|Preliminary input checks only. No saved scan.|
|Signed in|GET `/auth/me`, PATCH `/users/me`, POST `/users/me/password`|Profile and password|
|Signed in|GET or PATCH `/preferences`|Theme|
|Signed in|POST `/detect/{kind}`|Six concrete analysis routes|
|Signed in|GET `/history`, GET or DELETE `/history/{analysis_id}`|Filtered records, owned details and deletion|
|Signed in|GET `/analytics/summary`, `/analytics/activity`, `/analytics/distribution`|Counts, UTC activity and grouped data|

`{kind}` abbreviates `image`, `video`, `audio`, `text`, `document` or `screenshot`. File routes use multipart field `file`. Image detection also accepts `mode` set to `general` (default) or `facial`. Text uses JSON `{"text":"Your passage"}`. Concrete detection routes precede the generic unavailable/unknown fallback. Report printing uses loaded history details in the browser.

## Privacy and failure behavior

- The API processes uploads locally and cleans temporary uploads and derived files on normal completion and handled errors. It does not save original media, submitted text, full OCR output or text chunks in history. This is application cleanup, with no guarantee of secure erasure after a crash.
- PostgreSQL retains accounts, password hashes, preferences and owned reports. Reports may contain filenames, sizes, formats, dates, software metadata, author-field presence, crop coordinates, timestamps, counts, scores, warnings and findings. Treat exported PDFs and local fixtures as separate copies. Deleting history removes associated findings.
- Application request logs record request ID, method, route template, status and timing. Error handlers may record exception types. Uvicorn access logging is disabled by the app. Keep logs, `.env`, local database files and `.local` private.
- Validation rejections may produce no record. Failures after processing begins can create failed records. Failed and pending scans do not count as completed classifications. Session expiry requires signing in again.

## Tests and measured results

Run from the repository root with the isolated test database configured. Run backend tests first so the test migration is applied. Some ordinary checks use local media tools. The browser smoke requires Chrome, local image weights, the bundled portrait and scan fixtures and free ports 5181 and 8001.

~~~powershell
Set-Location backend
$env:HF_HUB_OFFLINE='1'
.\venv\Scripts\python.exe -m pytest -q -k "not test_real_"
Set-Location ..\frontend
npm.cmd run typecheck
npm.cmd run build
if (!(Test-Path ..\.local)) { New-Item -ItemType Directory ..\.local }
npm.cmd run smoke
~~~

For all six real-model checks and complete browser coverage, set the fixture variables in [Phase 12](PHASE12.md) before running the smoke commands there. Missing local fixtures must be supplied from authorized sources. From the root, reproduce the image pilot with the evaluation packages installed.

~~~powershell
backend/venv/Scripts/python.exe ml/evaluation/image/evaluate.py --output ml/evaluation/phase12
backend/venv/Scripts/python.exe ml/evaluation/phase12/check_results.py
~~~

**Recorded Phase 12 run** — 132 ordinary backend checks and six separate real-model checks passed. Chrome workflows, typecheck and build passed. The test client emitted an HTTPX deprecation warning. These results establish that the tested paths ran locally.

**Phase 13 documentation check** — the homepage, API docs, database readiness and module listing returned HTTP 200. The API overview was checked against the running OpenAPI schema and route registration order. The Phase 12 results above come from saved logs. A fresh full regression run and a clean-machine installation were outside this documentation check and remain unverified.

[Portrait pilot v1](ml/datasets/image/README.md) used four NASA/Bill Ingalls photographs and four generated panels from one sheet. All eight were test-only and already examined in Phase 4. Each model scored the originals and five paired transformations. The 96 predictions represent eight source examples. Identity overlap with pretraining is unknown. No labeled face swaps were included.

|Baseline at 0.50|Accuracy|ROC-AUC|False positive rate|False negative rate|App coverage|
|---|---:|---:|---:|---:|---:|
|[General](ml/evaluation/phase12/general/evaluation_report.md)|50%|0.6875|0%|100%|100%|
|[Facial](ml/evaluation/phase12/facial/evaluation_report.md)|37.5%|0.1875|25%|100%|87.5%|

App coverage uses the separate 0.20 and 0.80 thresholds. JPEG quality 65 changed four facial application labels. Later video and speech pilots are linked above. Broader validation and independent text, document and screenshot benchmarks remain open.
