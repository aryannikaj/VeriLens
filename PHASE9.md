# Phase 9 · Screenshot analysis

Open [Screenshot Detection](http://127.0.0.1:5180/detect/screenshot) after signing in. The API accepts one multipart file named file at POST /api/v1/detect/screenshot. Account ownership, history, the shared inference slot and the existing general image and English text checkpoints are reused.

JPG, JPEG, PNG and WEBP are limited to 10 MiB. The shared image decoder checks the signature, actual format, decoded pixel limit and dimensions. It rejects animation, applies EXIF orientation and composites transparency over white. The UI keeps only a local preview while the file is selected.

The OCR check requires pytesseract, a successful Tesseract version check and English data. The executable receives a grayscale PNG of at most 2000 × 2000 pixels through stdin with an eight-second timeout. The original upload is temporary. Neither OCR text nor pixels are saved in the report. The report retains the filename, dimensions, format, counts, model status, revisions, separate scores, processing time and coverage warnings. A missing OCR count means extraction was unavailable or failed. Zero means OCR ran and found no text.

English scoring requires at least 30 words containing letters and uses the Phase 7 language check. Over 5,000 words or 50,000 characters skips text scoring. Missing tools, skipped scoring and inference errors produce a partial report. A missing score is never replaced with zero. Both scores are uncalibrated. The models cannot localize edits, establish authenticity or verify a transaction, payment or conversation.

## Local verification

On this Windows installation Tesseract 5.5.6 and pytesseract 0.3.13 were already present. For a new Windows installation use `winget install -e --id tesseract-ocr.tesseract --source winget` and install backend/requirements.txt in the backend virtual environment. Set TESSERACT_CMD in backend/.env if using a nonstandard executable path.

```powershell
& 'C:/Program Files/Tesseract-OCR/tesseract.exe' --version
& 'C:/Program Files/Tesseract-OCR/tesseract.exe' --list-langs
cd backend
$env:SCREENSHOT_SMOKE='1'
venv/Scripts/python.exe -m pytest -q tests/test_screenshot.py
venv/Scripts/python.exe -c "from tests.test_document import picture; from pathlib import Path; Path('../.local/screenshot-smoke.png').write_bytes(picture(True))"
$env:SCREENSHOT_SMOKE=(Resolve-Path ../.local/screenshot-smoke.png).Path
cd ../frontend
npm.cmd run build
npm.cmd run smoke
```

These checks use an original text-on-image PNG fixture and the isolated PostgreSQL test database. They measure functionality only.
