# Sampled video faces

> Historical notes. For current setup, supported features and commands, use the [project README](../README.md).

Use the existing [PostgreSQL and account setup](accounts.md) and [facial weights](image-detection.md). No schema migration or additional model is required. The project uses CPU inference locally.

## Start locally

Use a recent FFmpeg build with ffprobe, H.264, VP9 and PNG support. This workspace uses the WinGet Gyan.FFmpeg.Essentials 9.1 archive extracted under .local/ffmpeg. The installer referenced an incorrect nested folder. In backend/.env set FFMPEG_DIR to the extracted bin directory relative to backend or use an absolute path. If both programs are already on PATH omit FFMPEG_DIR. Restart the API after changes.

```powershell
# From the project root with PostgreSQL running, in separate terminals
cd backend
venv/Scripts/python.exe -m uvicorn app.main:app --reload --reload-dir app --port 8000
```

```powershell
cd frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5180
```

Sign in and open Video Detection. GET /api/v1/detect/modules reports the face locator, both media executables and the lazy facial model. The model state not_loaded means files are present and will be verified on first use. Missing tools return 503 with setup guidance.

POST /api/v1/detect/video accepts a bearer token and a single multipart file field named file. The public /validate/video endpoint still performs only preliminary file checks. The authenticated route enforces 50 MB (50 × 1024² bytes), MP4 or WebM signatures, a decodable video track up to 8,847,360 pixels and positive ffprobe duration up to 20 seconds. Both container and selected track durations are checked when available. Use H.264 MP4 or VP9 WebM for browser compatibility. Files without duration metadata, including some live WebM recordings, are rejected.

## Interpretation and storage

VIDEO_MAX_FRAMES defaults to 10, configurable from 1 to 10. FFmpeg decodes the first non-cover video stream and writes only the first encountered frame in each occupied equal time interval, scaled to fit 1280 × 1280. Timestamps come from presentation times relative to the first frame, in seconds. Sparse clips can yield fewer frames. Media subprocesses use fixed argument lists, restricted protocols, allocation and thread limits, and timeouts of 8 seconds for probing and 30 seconds for extraction. These checks cannot guarantee detection of every damaged packet.

Only the largest suitable detected face per sample is scored by the existing facial pipeline. Other faces, audio and motion are excluded. Skipped frames have null scores and are omitted from the arithmetic mean. With no usable faces the mean is null. The score is uncalibrated and cannot establish authenticity. The small Phase 4 pilot missed generated portraits. VIDEO_SCORE_LOW_THRESHOLD and VIDEO_SCORE_HIGH_THRESHOLD can be set as an ordered pair between 0 and 1 for reporting only. Classification remains inconclusive pending independent video evaluation.

Validation errors before processing do not create scans. Once processing starts, failures are recorded as failed. Each owner can reopen their report with model revision, frame scores, counts, duration and elapsed time through History. Temporary media is removed on success and exceptions. The locally created test input is separate from uploads.

## Verification

```powershell
# From the root. Use an authorized face clip with a visible frontal face.
$env:VIDEO_SMOKE=(Resolve-Path .local/video-smoke.mp4).Path
cd backend
venv/Scripts/python.exe -m pytest -q
cd ../frontend
npm.cmd run build
npm.cmd run smoke
```

The isolated PostgreSQL test suite passed all 100 tests with one existing Starlette TestClient deprecation warning. The production build and Chrome smoke passed, including dashboard count and reopening the saved video report. A real VP9 WebM test checked four timestamps on a 7 fps clip. The local MP4 smoke used a two-second, 12 fps encoding of the existing generated Phase 4 portrait sheet. All ten samples were usable, mean 0.18953, inconclusive. This verifies the software path only. No independent real-world video accuracy evaluation was performed. Without VIDEO_SMOKE the optional face clip checks are skipped.
