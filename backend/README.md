# VeriLens AI API · Phase 9

[Screenshot analysis and OCR verification](../PHASE9.md)

[PDF, DOCX and OCR setup](../PHASE8.md)

[Text detection and tokenizer setup](../PHASE7.md)

[Speech API setup and model details](../PHASE6.md)

[Video API setup, sampling and verification](../PHASE5.md)

[Local model installation, image preprocessing, JWT examples, API responses, evaluation and privacy](../PHASE4.md)

POST /api/v1/detect/image authenticates the caller before parsing the multipart file and optional general or facial mode. It runs only local processors and safetensors. The two classifiers are experimental and missed all four generated portraits at 0.50 on the initial pilot. The public validation routes remain preliminary. Database setup below is required.

**[Start here for PostgreSQL installation, environment variables, migrations, account APIs, JWT examples and isolated tests](../PHASE3.md)**

This service uses PostgreSQL and signed bearer tokens for private account operations. The public validation endpoints described below perform preliminary checks only. A successful validation does not establish authenticity, complete file integrity or safety.

## Design and dependencies

FastAPI provides type-driven request parsing, response validation and interactive OpenAPI documentation. Uvicorn runs the ASGI application. Pydantic defines contracts and Pydantic Settings reads configuration. Python-multipart parses file uploads. Pytest runs offline tests with FastAPI TestClient and HTTPX. See [requirements.txt](requirements.txt) for tested direct versions.

The React client calls routes in app/api/v1. Pydantic schemas define the input and response shapes. Services coordinate processing, while utils contains signature checks, filename rules, counting and response helpers. The core package handles settings, middleware, logging and errors. A single registry drives module descriptions and file route registration.

Python's pathlib and tempfile handle directories and the startup write probe. UUIDs identify requests and temporary files. Hashlib computes SHA-256 while copying chunks. The detector protocol separates model loading, preprocessing, prediction, result generation and metadata. A future implementation can supply its own feature types without changing the validation API. The result schema includes findings and score semantics. A score alone does not establish a calibrated probability.

## PowerShell setup

Complete the [database setup and migrations](../PHASE3.md) before starting Uvicorn. Run from backend. The existing environment uses Python 3.11.15. For a fresh installation with a Python 3.11 interpreter on PATH use the following commands. With multiple versions use `py -3.11 -m venv venv` for the first step.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m pip check
uvicorn app.main:app --reload --port 8000
```

With the existing environment, skip installation. The following works without PowerShell activation.

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000 --reload-dir app
```

The server listens on 127.0.0.1 by default. Run `python -m app.main` in the activated environment to use HOST and PORT from settings. Uvicorn CLI flags control its own bind address.

## Environment

[.env.example](.env.example) lists all defaults. For a fresh installation, replace database and JWT placeholders in a private backend/.env file. Keep existing local overrides when editing. System environment variables take priority. Restart the backend after changes.

- APP_NAME, APP_VERSION and APP_ENV supply metadata. DEBUG is reserved for development and never enables traceback responses. LOG_LEVEL sets DEBUG, INFO, WARNING or ERROR.
- API_PREFIX defaults to /api/v1. ALLOWED_ORIGINS accepts a JSON array of explicit browser origins. Both localhost and 127.0.0.1 on port 5173 are allowed by default. Add the exact frontend origin when changing ports.
- UPLOAD_DIRECTORY resolves from backend, regardless of the launch directory. The default is temp_uploads. It is never mounted as a public route.
- MAX_*_SIZE_MB, MAX_*_DURATION_SECONDS, MAX_DOCUMENT_PAGES, MAX_TEXT_WORDS and MAX_TEXT_CHARACTERS configure registry limits. One MB here is 1,048,576 bytes, matching the browser.
- The frontend defaults to VITE_API_BASE_URL=http://localhost:8000/api/v1. Change frontend/.env and restart Vite if the host, port or prefix changes. Local browser preview rules use the default limits. Update those separately if changing server limits.

## HTTP routes

| Method | Path | Purpose |
|---|---|---|
| GET | / | Application and documentation links |
| GET | /api/v1/health | Process status, version, environment and unchecked database and unconfigured model status |
| GET | /api/v1/detect/modules | All capabilities, limits and pending checks |
| POST | /api/v1/validate/image | JPG, JPEG, PNG, WEBP up to 10 MB |
| POST | /api/v1/validate/video | MP4 or WebM up to 50 MB. preliminary signature checks only |
| POST | /api/v1/detect/video | Bearer token, multipart file, 50 MB and 20 seconds enforced |
| POST | /api/v1/validate/audio | WAV, MP3 or FLAC up to 10 MB. preliminary signature checks only |
| POST | /api/v1/detect/audio | Bearer token, multipart file, 10 MB and 2.5–30 seconds of speech |
| POST | /api/v1/detect/text | Bearer token and JSON text field, English, 5,000 words and 50,000 characters maximum |
| POST | /api/v1/validate/text | JSON text up to 5,000 words and 50,000 Unicode code points |
| POST | /api/v1/validate/document | PDF or DOCX up to 20 MB. preliminary signature checks only |
| POST | /api/v1/detect/document | Bearer token and multipart file, 20 MB max, 10 pages for PDF only |
| POST | /api/v1/validate/screenshot | Preliminary JPG, JPEG, PNG or WEBP checks up to 10 MB |
| POST | /api/v1/detect/screenshot | Bearer token and one multipart file. Separate image and English OCR text scores |
| POST | /api/v1/detect/image | JWT, file and optional mode. Full decode and local inference |
| POST | /api/v1/detect/{modality} | Fallback returns 404 for unknown modules |

## Try the API

Open [Swagger UI](http://localhost:8000/docs), expand a validation route, choose **Try it out**, enter JSON or select a file in the file field, and choose **Execute**. Inspect checks, pending fields, request ID and timing. See [ReDoc](http://localhost:8000/redoc) and [OpenAPI JSON](http://localhost:8000/openapi.json) for the schema.

From backend in PowerShell, with the API running, try these requests.

```powershell
$api = "http://localhost:8000/api/v1"
Invoke-RestMethod "$api/health"
Invoke-RestMethod "$api/detect/modules"
Invoke-RestMethod "$api/validate/text" -Method Post -ContentType "application/json" -Body '{"text":"Hello world"}'
curl.exe -F "file=@../frontend/src/assets/scan.png" "$api/validate/image"
curl.exe -i -X POST "$api/detect/unknown"
```

Example text response with an illustrative request ID

```json
{
  "success": true,
  "message": "Text validation completed",
  "request_id": "99c67a95-e768-49ff-a3fe-67df687b4bff",
  "data": {
    "modality": "text",
    "word_count": 2,
    "character_count": 11,
    "validation_status": "passed",
    "model_status": "not_loaded"
  }
}
```

Example unavailable detector response

```json
{
  "success": false,
  "message": "Unknown detection module.",
  "error_code": "UNSUPPORTED_MODALITY",
  "request_id": "ea664804-9c17-46f5-8dfa-7664a2e92b8d",
  "details": {}
}
```

Validation returns 200. Malformed input uses 400, unknown modules 404, excessive size or text length 413, unsupported or conflicting formats 415, schema failures 422 and unexpected failures 500. Responses include X-Request-ID and X-Process-Time-Ms, measured through response start. Application logs use route templates and omit file contents, submitted text and query strings.

## Processing boundaries

File routes take multipart form data with a file field. A request-wide cap allows 64 KiB above the file limit for form framing. The text request cap allows 12 bytes per configured character plus 4 KiB for JSON overhead. Middleware checks declared lengths and counts received bytes even without a length header. The framework may spool multipart files before the service runs.

The service validates the filename, extension and declared MIME type. Missing or generic MIME types still require a matching signature. It copies 64 KiB chunks to a UUID path, checks the actual size and computes the digest incrementally. Cleanup runs on success and exceptions. The framework closes its own multipart resources. Unexpected process termination can leave temporary files, so this is not a secure erasure guarantee.

DOCX identification inspects ZIP metadata only. It checks required package entries without extracting content. The conservative limits exclude ZIP64, archive comments, encrypted entries, more than 2,048 entries, central directories above 512 KiB and declared expanded sizes above 100 MiB. Some legitimate containers and uncommon brands may be rejected. DOCX page counts depend on rendering. Text counts whitespace-separated words and original Unicode code points including whitespace.

## Tests and next phases

```powershell
.\venv\Scripts\python.exe -m pytest -v
```

Tests require the separate PostgreSQL test database and use temporary directories, small synthetic headers and the repository frontend configuration. They use local PostgreSQL and require no internet or model weights. The tested Starlette version warns about future HTTPX TestClient support. The requested HTTPX integration currently passes.

Account data and preferences persist in PostgreSQL. All six authenticated analysis services save genuine reports. The browser may enforce local duration checks independently. Image inference requires the separate authenticated image route.
