# Phase 8 · Document analysis

Use the existing PostgreSQL database, image and text checkpoints and virtual environment. From the project root in PowerShell:

```powershell
winget install -e --id tesseract-ocr.tesseract --source winget
cd backend
venv/Scripts/python.exe -m pip install -r requirements.txt
venv/Scripts/python.exe -m uvicorn app.main:app --reload --reload-dir app --port 8000
```

In a second terminal run `cd frontend` then `npm.cmd run dev -- --host 127.0.0.1 --port 5180`. Open [Document Detection](http://127.0.0.1:5180/detect/document). The local installation uses Tesseract 5.5.6 with English data. If installed elsewhere, set TESSERACT_CMD in backend/.env to the executable path and restart. Verify with `& 'C:/Program Files/Tesseract-OCR/tesseract.exe' --list-langs`.

POST /api/v1/detect/document requires a bearer token and multipart file. The public validation endpoint remains preliminary. Reports include separate model revisions and scores. The document score stays null and classification stays inconclusive. Date ordering and missing internal image references are observations only. The system cannot verify signatures or prove forgery.

## Coverage and safety

- Maximum 20 MiB. PDF has a ten-page limit. DOCX pagination depends on rendering and is not inferred. The browser displays file information without opening active document content.
- Extraction runs in a separate process with a 25-second timeout and a 768 MiB Windows process memory cap. DOCX permits at most 1,024 entries, 40 MiB expanded total, 10 MiB per entry, 5 MiB per XML part and a 200 to 1 compression ratio. DTDs, entities, macro projects and encrypted packages are rejected. External relationships are ignored. Only sanitized body XML is passed to python-docx. Paragraphs inside tables are included.
- PDF pages with fewer than 30 alphanumeric characters are candidates for English OCR. Each raster is limited to four million pixels. OCR has six seconds per page and a shared 55-second budget from request processing start. The longer of native and recognized text is retained in memory. OCR can miss content. Missing OCR leaves an explicit partial report when needed.
- Inference uses up to 50,000 characters and 5,000 words. The Phase 7 English and minimum length checks apply. Image analysis uses the general Phase 4 classifier on up to five eligible raster images from the first 20 candidates. Repeated PDF resource IDs are counted once. Images are bounded to eight million source pixels and downscaled to fit 1280 × 1280. Scanned page images may themselves be candidates. A score is not evidence of tampering.
- The 100-second analysis budget is checked between model calls. A running forward pass can finish after the deadline. Temporary files are removed after processing. The database retains filename, technical details, date and software findings, author field presence, warnings and numeric results. It excludes the original document, author names, body text, OCR text, token IDs and image files.

## Local verification

```powershell
# From the backend directory with the isolated test database
$env:DOCUMENT_SMOKE='1'
venv/Scripts/python.exe -m pytest -q tests/test_document.py
venv/Scripts/python.exe -c "from tests.test_document import pdf; from pathlib import Path; Path('../.local/doc-smoke.pdf').write_bytes(pdf(images=1))"
$env:DOCUMENT_SMOKE=(Resolve-Path ../.local/doc-smoke.pdf).Path
cd ../frontend
npm.cmd run build
npm.cmd run smoke
```

The smoke fixtures are generated locally from original text and graphics. They test function, not detection accuracy.

The complete regression suite passed 125 tests with one existing Starlette TestClient deprecation warning. Real inference on the PDF, scanned PDF and DOCX fixtures produced separate text and image scores. English OCR recovered 36 words on the scanned page. The DOCX yielded 37 words including the table cell. The frontend production build and Chrome checks for dashboard refresh and saved history passed.
