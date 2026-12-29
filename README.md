# VeriLens AI

**Image detection** automatically selects Portrait256 for detected faces in 256 × 256 JPEGs. Use the checkbox to force this model if the locator misses an original face crop. Larger images use Organika's SDXL detector for noncommercial use. Small or narrow images use SigLIP. [See selection rules and results](ml/evaluation/GENERAL.md).

**Facial detection** scores the largest detected face separately. Opposing high and low signals from the face and whole image give an inconclusive result. All labels are provisional. A low score cannot establish authenticity.

**Video update** — Each scan scores full frames. The default adds separate largest-face scores when possible. The [18-clip evaluation](ml/evaluation/VIDEO.md) found frequent false positives. All scores are uncalibrated and the verdict remains inconclusive.


**Optional face crop experiment** — in Image → Facial Deepfake Detection, select the 256 × 256 classifier for already cropped faces. The API accepts multipart mode `facial_crop` and records facial reports with model ID `VeriLens/face16`. [Dataset checks, measurements and reproduction](ml/evaluation/kaggle/README.md).

**Portrait update** — [results and limitations](ml/evaluation/portrait14/README.md). Facial image mode uses an additional locally trained classifier for tight single-face crops and selected small portraits. The eight-image pilot below describes the original checkpoints.

VeriLens lets signed-in users check images, videos and English text for signs of AI generation. All inference runs locally. Scores cannot establish authenticity.

**The central finding:** at a fixed 0.50 evaluation cutoff, both original image models missed all four generated portraits in a small pilot. A low score is weak evidence. Read the [evaluation](PHASE12.md) before interpreting a result.

[Interview guide and demo](INTERVIEW.md) · [Saved reports](PHASE11.md) · [Test commands and evaluation](PHASE12.md)

## What works

**Implemented** — registration, login, profile and theme settings, three authenticated workflows, local previews, input validation, scoped history, report deletion, browser printing with Save as PDF where supported, and database-backed activity and distribution charts. Dashboard counts are all-time with seven days of activity. Analytics uses inclusive UTC calendar dates over 7, 14 or 30 days.

|Workflow and guide|Default input limits|What the result covers|
|---|---|---|
|[Image](PHASE4.md)|JPG/JPEG, PNG, WebP, 10 MiB|Whole image or largest suitable face. Standard facial mode also checks the whole image when a face is scored. The dedicated crop mode scores only the face. No suitable face gives a null facial score.|
|[Video](ml/evaluation/VIDEO.md)|MP4/WebM, 50 MiB, 20 s|Up to ten samples. Full-frame and optional facial medians are reported separately.|
|[Text](PHASE7.md)|5,000 words and 50,000 characters|English, at least 30 words containing letters for scoring. Token-weighted chunk scores from ModernBERT.|

Still images are limited to 20 million decoded pixels and 32,768 pixels per side. Animation is rejected. A supported container can still have an unsupported codec. Try H.264 MP4 or VP9 WebM. The UI uses the default limits. Keep it aligned if changing backend settings.

**Limitations** — Scores are uncalibrated. Image and text bands are preliminary. Video verdicts remain inconclusive.

**Planned improvements** — collect independent labeled datasets, separate related sources and identities across splits, validate thresholds on development data, then measure results on untouched test data. Review error rates across generators, languages and compression levels before expanding claims.

## Architecture

~~~mermaid
flowchart TD
  UI[React and TypeScript] -->|JWT plus multipart or JSON| API[FastAPI routes and Pydantic validation]
  API --> S[Analysis services with a dedicated text slot]
  API -->|Accounts, history, analytics| DB[(PostgreSQL)]
  S -->|SQLAlchemy records and findings| DB
  S --> I[Image]
  S --> V[Video sampling]
  S --> T[English text]
  I --> G[Whole image · Portrait256, SDXL detector or SigLIP]
  I --> F[Face locator and facial ViT]
  V --> F
  V --> G2[Whole-frame SigLIP]
  T --> R[ModernBERT]
~~~

- **Browser** — React 19, TypeScript, Vite, React Router, Tailwind CSS, Lucide and Recharts. The shared Fetch client passes the in-memory JWT and supports cancellation. Stopping a wait may leave the server processing the request.
- **API** — Python 3.11, FastAPI, Uvicorn, Pydantic Settings, SQLAlchemy, psycopg and Alembic. PyJWT handles signed access tokens and Argon2id hashes passwords. PostgreSQL stores relational records and JSONB evidence. Queries filter by authenticated owner.
- **Inference** — PyTorch, Transformers, safetensors, NumPy, Pillow, OpenCV, FFmpeg, ffprobe and langdetect. CPU is the default.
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
|Models|Four local snapshots passed the manifest hash checks|Existing matching files are reused. The API warms ModernBERT during startup. Other models load on demand.|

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

Open [VeriLens](http://127.0.0.1:5180/) and register or sign in. Check [API docs](http://127.0.0.1:8000/docs), [database readiness](http://127.0.0.1:8000/api/v1/health/ready) and [module state](http://127.0.0.1:8000/api/v1/detect/modules). Readiness HTTP 200 confirms database connectivity. A cold model can show `not_loaded`. Inspect individual modes and run a real analysis to verify inference. Ctrl+C stops each application server.

### Fresh machine or checkout

Copying the source does not install the machine-specific tools or initialize a database. The following instructions assume a new working directory and a local PostgreSQL server on port 5432.

1. Install 64-bit Python 3.11, Node 22.12 with npm, PostgreSQL with psql and Chrome for browser tests. Add FFmpeg and ffprobe to PATH or configure `FFMPEG_DIR`.

~~~powershell
node --version
npm.cmd --version
# When tools are on PATH
ffmpeg.exe -version
ffprobe.exe -version
# Adjust for the installed location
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
~~~

In `frontend/.env` set `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`. Only put public configuration in Vite variables. Restart the servers after changes.

5. Download the model snapshots from the repository root. Initial downloads need internet. The scripts reuse matching files and verify SHA-256 hashes. Then run the migration and application commands above using your running PostgreSQL instance.

~~~powershell
Set-Location backend
.\venv\Scripts\python.exe scripts\download_image_models.py
.\venv\Scripts\python.exe scripts\download_text_model.py
~~~

## Local models

Model details are in the [image](backend/app/detectors/image/manifest.json) and [text](backend/app/detectors/text/manifest.json) manifests.

|Folder|Hugging Face ID|Revision|Card license|
|---|---|---|---|
|image/general|Ateeqq/ai-vs-human-image-detector|`60e82406916921b823616bee33397baab38af3f0`|Apache-2.0|
|image/sdxl|[Organika/sdxl-detector](https://huggingface.co/Organika/sdxl-detector)|`b37fede8562cb72b89ec201c0987f96ba21b518a`|[CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/), noncommercial|
|image/facial|shunda012/vit-deepfake-detector|`2e4603843cfc4f3458cfe3f672cdb22869c89a3e`|Apache-2.0|
|text_modernbert|rasbt/ai-text-detector-modernbert|`a6efd4bf6ecd852f332b2569ae0f98cae13b7985`|Apache-2.0|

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
|Signed in|POST `/detect/{kind}`|Three concrete analysis routes|
|Signed in|GET `/history`, GET or DELETE `/history/{analysis_id}`|Filtered records, owned details and deletion|
|Signed in|GET `/analytics/summary`, `/analytics/activity`, `/analytics/distribution`|Counts, UTC activity and grouped data|

`{kind}` abbreviates `image`, `video` or `text`. File routes use multipart field `file`. Image detection accepts `mode` set to `general` (automatic selection), `facial`, `portrait_256` or `facial_crop`. Text uses JSON `{"text":"Your passage"}`. Concrete detection routes precede the generic unavailable/unknown fallback. Report printing uses loaded history details in the browser.

## Privacy and failure behavior

- The API processes uploads locally and cleans temporary uploads and derived files on normal completion and handled errors. It does not save original media, submitted text or text chunks in history. This is application cleanup, with no guarantee of secure erasure after a crash.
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

Set IMAGE_SMOKE=1, TEXT_SMOKE=1 and VIDEO_SMOKE to a local authorized short video with a face for the corresponding real-model checks.

~~~powershell
backend/venv/Scripts/python.exe ml/evaluation/image/evaluate.py --output ml/evaluation/phase12
backend/venv/Scripts/python.exe ml/evaluation/phase12/check_results.py
~~~



[Portrait pilot v1](ml/datasets/image/README.md) used four NASA/Bill Ingalls photographs and four generated panels from one sheet. All eight were test-only and already examined in Phase 4. Each model scored the originals and five paired transformations. The 96 predictions represent eight source examples. Identity overlap with pretraining is unknown. No labeled face swaps were included.

|Baseline at 0.50|Accuracy|ROC-AUC|False positive rate|False negative rate|App coverage|
|---|---:|---:|---:|---:|---:|
|[General](ml/evaluation/phase12/general/evaluation_report.md)|50%|0.6875|0%|100%|100%|
|[Facial](ml/evaluation/phase12/facial/evaluation_report.md)|37.5%|0.1875|25%|100%|87.5%|

See the [video evaluation](ml/evaluation/VIDEO.md) for scope and limitations.
