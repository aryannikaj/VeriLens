# English text detection

> Historical notes. For current setup, supported features and commands, use the [project README](../README.md).

The [Apache-2.0 ModernBERT checkpoint](https://huggingface.co/rasbt/ai-text-detector-modernbert/tree/a6efd4bf6ecd852f332b2569ae0f98cae13b7985) was fine-tuned on [human-vs-ai-50k](https://huggingface.co/datasets/rasbt/human-vs-ai-50k). The [manifest](../backend/app/detectors/text/manifest.json) pins the revision and file hashes. This replaces the GPT-2 detector for new text reports and for document and screenshot text scoring. Previously saved results retain their original model.

## Local setup

Keep the existing [PostgreSQL and authentication setup](accounts.md). With the Phase 6 environment installed, run these commands from the project root.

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

Sign in and open [Text Detection](http://127.0.0.1:5180/detect/text). POST /api/v1/detect/text accepts a bearer token and a JSON object with one string field named text. The validation-only endpoint remains separate. GET /api/v1/detect/modules shows language support and model state. The API verifies the files in backend/model_weights/text_modernbert and warms the model once per process on CPU before accepting requests. Wait for startup to complete. This shifts loading time to startup. Missing weights leave the other workflows available. Inference uses evaluation mode without gradients, remote code or network calls.

## Interpreting reports

The API accepts at most 5,000 whitespace-delimited words and 50,000 Unicode code points. Empty and malformed inputs are rejected. The operational minimum is 30 words containing letters. Local langdetect uses seed 0 and requires English as its top result with a score of at least 0.90. This heuristic can misidentify ambiguous or multilingual writing. Short or unsupported passages produce no score, no chunks and an explanation. The configured model is identified even when it did not run.

The original string is encoded once with the checkpoint’s byte-level tokenizer. Content token IDs are divided into balanced, consecutive windows of up to 510 tokens plus two boundary tokens. There is no overlap or truncation. The CPU cap is 512 including boundaries even though the model supports 8192. Each score is the AI softmax value (index 1, human is 0) after dividing logits by the supplied temperature. VeriLens has not validated calibration on its own inputs. The aggregate is the sum of each score multiplied by its content token count, divided by all content tokens. The submitted text, token IDs and chunk contents are excluded from storage. PostgreSQL retains per-user counts, numeric scores, model details, timing and report metadata.

New standalone text reports use the unrounded token-weighted mean. At or below 0.25 the label is human_written. At or above 0.75 it is ai_generated. Missing and intermediate scores are inconclusive. Existing reports keep their original labels. Run `venv/Scripts/python.exe -m alembic upgrade head` in backend before restarting the API. Standalone text inference has one dedicated slot per process. The uncalibrated scores cannot prove authorship or identify individual AI-generated sentences. False positives, paraphrasing, mixed authorship, short text and unfamiliar generators limit interpretation. No independent thresholds or accuracy estimates are available.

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

The previous RoBERTa run with all three smoke flags enabled passed 118 backend tests with one existing Starlette TestClient deprecation warning. Type checking, production build and Chrome smoke passed, including multi-chunk scoring, dashboard counts, reopening the saved report and regression checks for the previous modalities.

Previous RoBERTa CPU smoke scores were 0.000263 for Tim Peters’s The Zen of Python from the local standard library, 0.002184 for the original AI-written station garden passage in tests/test_text_detection.py, and 0.940083 for that passage repeated nine times across two chunks. The change with repetition illustrates a limitation. These are functionality checks only.


## Remaining evaluation

Test the provisional rules against matched human and generated passages with separate authors and prompts across splits. Report false positives, missed detections and abstentions on untouched examples. No reliability claim for GPT-4, Claude, Gemini or other specific generators follows from these functional checks.

## ModernBERT local smoke results

A fresh Python process spent 27.3 seconds loading dependencies and the model. One warmup forward pass took 0.13 seconds. These figures vary with disk cache and CPU load. The startup hook pays that cost before the API starts accepting requests.

|Existing API test fixture|Previous score|ModernBERT score|ModernBERT processing time|
|---|---:|---:|---:|
|The Zen of Python|0.000263|0.001493|491 ms|
|Generated station garden passage|0.002184|0.990650|220 ms|
|Same passage repeated nine times|0.940083|0.361062|1246 ms|

The repetition case returned inconclusive. The first two fixtures are single examples and the third reuses one of them. They check functionality and sensitivity to repetition, not general accuracy.
