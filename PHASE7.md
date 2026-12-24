# Phase 7 · English text detection

The [MIT-licensed RoBERTa detector](https://huggingface.co/openai-community/roberta-base-openai-detector/tree/6cba99c003b711c7fe94f8a3aa2be35a792cb6fa) was fine-tuned to identify output from GPT-2 (1.5B). The [manifest](backend/app/detectors/text/manifest.json) pins the model, card, tokenizer and hashes at revision 6cba99c003b711c7fe94f8a3aa2be35a792cb6fa. The sequence classifier uses its classification head and disables the optional RoBERTa pooler. Two unused pooler tensors in this checkpoint produce an expected Transformers warning. Missing or mismatched classifier parameters fail loading.

## Local setup

Keep the existing [PostgreSQL and authentication setup](PHASE3.md). With the Phase 6 environment installed, run these commands from the project root.

```powershell
cd backend
venv/Scripts/python.exe -m pip install langdetect==1.0.9
venv/Scripts/python.exe scripts/download_text_model.py
venv/Scripts/python.exe -m uvicorn app.main:app --reload --reload-dir app --port 8000
```

In another terminal run the following from the root.

```powershell
cd frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5180
```

Sign in and open [Text Detection](http://127.0.0.1:5180/detect/text). POST /api/v1/detect/text accepts a bearer token and a JSON object with one string field named text. The validation-only endpoint remains separate. GET /api/v1/detect/modules shows language support and model state. The lazy loader verifies the files and loads the tokenizer and safetensors once per process on CPU. Inference uses evaluation mode without gradients, remote code or network calls.

## Interpreting reports

The API accepts at most 5,000 whitespace-delimited words and 50,000 Unicode code points. Empty and malformed inputs are rejected. The operational minimum is 30 words containing letters. Local langdetect uses seed 0 and requires English as its top result with a score of at least 0.90. This heuristic can misidentify ambiguous or multilingual writing. Short or unsupported passages produce no score, no chunks and an explanation. The configured model is identified even when it did not run.

The original string is encoded once with the checkpoint’s byte-level tokenizer. Content token IDs are divided into balanced, consecutive windows of up to 510 tokens plus two boundary tokens. There is no overlap or truncation. Each score is the softmax value for Fake (index 0, Real is 1). The aggregate is the sum of each score multiplied by its content token count, divided by all content tokens. The submitted text, token IDs and chunk contents are excluded from storage. PostgreSQL retains per-user counts, numeric scores, model details, timing and report metadata.

All classifications remain inconclusive. The uncalibrated scores cannot prove authorship or identify individual AI-generated sentences. False positives, paraphrasing, mixed authorship, short text and unfamiliar generators limit interpretation. No independent thresholds or accuracy estimates are available.

## Verification

Set TEXT_SMOKE to 1 for actual local model checks. The optional audio and video fixtures from previous phases can also be enabled.

```powershell
# From the root with the isolated test database configured
$env:TEXT_SMOKE='1'
cd backend
venv/Scripts/python.exe -m pytest -q tests/test_text_detection.py tests/test_text_validation.py
cd ../frontend
npm.cmd run build
npm.cmd run smoke
```

The full run with all three smoke flags enabled passed 118 backend tests with one existing Starlette TestClient deprecation warning. Type checking, production build and Chrome smoke passed, including multi-chunk scoring, dashboard counts, reopening the saved report and regression checks for the previous modalities.

CPU smoke scores were 0.000263 for Tim Peters’s The Zen of Python from the local standard library, 0.002184 for the original AI-written station garden passage in tests/test_text_detection.py, and 0.940083 for that passage repeated nine times across two chunks. The change with repetition illustrates a limitation. These are functionality checks only.
